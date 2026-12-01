"""新交流题组的出题（文档 13 第 3、4 节；执行定义见文档 24）。三个子命令，依次执行：

  public            按 39 条母线重算的选取结果生成公开题：题目目录、参考解 key、给模型的隔离副本
  holdout --number N  为第 N 道公开题生成配对的保留题：依次试候选种子（至多 20 个），取第一个通过全部验收的
  commit            生成冻结时提交到仓库的哈希文件（公开题各文件的哈希；保留题清单加随机串之后的哈希）

保留题的一切（种子、负荷数据、参考方案、求解记录、日志）只写到仓库之外的不公开目录（默认 ~/griddc_private，可用环境变量 GRIDDC_PRIVATE 改）。
holdout 子命令在屏幕上只显示每个候选种子通过与否和原因类别，不显示任何容量数值。
不调用任何模型。
"""
import argparse
import hashlib
import importlib.util
import json
import os
import shutil
import sys
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from gdbench import ac_suite as S                          # noqa: E402


def _load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / "scripts" / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def private_dir() -> Path:
    p = Path(os.environ.get("GRIDDC_PRIVATE", str(Path.home() / "griddc_private"))).resolve()
    if ROOT in p.parents or p == ROOT:
        raise SystemExit(f"不公开目录不能放在仓库里：{p}")
    p.mkdir(parents=True, exist_ok=True)
    p.chmod(0o700)
    return p


def secret(name: str) -> str:
    f = private_dir() / name
    if not f.is_file():
        raise SystemExit(f"找不到 {f}。请先在集群上生成（内容不要给任何人看，也不要贴到对话里）：\n"
                         f"  python -c \"import secrets; print(secrets.token_hex(32))\" > {f} && chmod 600 {f}")
    s = f.read_text(encoding="utf-8").strip()
    if len(s) < 32:
        raise SystemExit(f"{f} 的内容太短")
    return s


def selection(results: Path):
    """读重算的汇总。返回 [(序号 1 至 8, 类别说明, 负荷水平, 母线, 物理类别, 该位置的 bus.json)]，空缺的行不返回。"""
    summ = json.loads((results / "summary.json").read_text(encoding="utf-8"))
    out = []
    for n, (label, level, bus, _) in enumerate(summ["selection"], 1):
        if bus is None:
            continue
        row = summ["levels"][str(round(level, 2))][str(bus)]
        bj = json.loads((results / f"L{level:.2f}" / f"bus{bus:02d}" / "bus.json").read_text(encoding="utf-8"))
        out.append((n, label, level, bus, row["cls"], bj))
    return out


def cmd_public(a):
    results, tasks, keys, sandbox = Path(a.results), ROOT / "bench_out_ac" / "tasks", ROOT / "bench_out_ac" / "keys", ROOT / "sandbox_ac"
    index = []
    for n, label, level, bus, cls, bj in selection(results):
        tid, c = S.public_id(n), bj["problems"]["C"]
        info = S.make_instance(tasks / tid, tid, bus, level)
        same = (tasks / tid / "network.json").read_bytes() == (results / f"L{level:.2f}" / f"bus{bus:02d}" / "instance" / "network.json").read_bytes()
        if not same:
            raise SystemExit(f"{tid}：重新生成的电网数据与重算时用的不是同一份，停止")
        S.write_prompt(tasks / tid, f"（原始算例的有功和无功同时乘以 {level:.2f}）")
        ref = dict(dc_mw=c["dc_mw"], plan=c["plan"], method=c["from_run"][0], start=c["from_run"][1])
        S.write_key(keys / f"{tid}.json", tasks / tid, ref, category=label, public=True, physical_class=cls,
                    notes=dict(level=level, recompute=dict(versions=bj["versions"], checks=c["checks"], rounds=c["rounds"], n_good=c["n_good"]),
                               five=dict(A=bj["A_dc_n1"], **{k: bj["problems"][k]["dc_mw"] for k in ("C", "CV", "CQ", "B")})))
        S.write_sandbox(tasks / tid, sandbox / tid, forbidden=(f"{c['dc_mw']:.1f}", f"{c['dc_mw']:.2f}"))
        index.append(dict(task_id=tid, number=n, category=label, level=level, bus=bus, physical_class=cls, kind=S.KINDS[n - 1],
                          total_p_mw=info["total_p_mw"], total_q_mvar=info["total_q_mvar"], files=S.file_hashes(tasks / tid)))
        print(f"{tid}：{label}，负荷水平 {level:.2f}，母线 {bus}，物理类别 {cls}；题目目录、key、隔离副本已生成")
    (ROOT / "bench_out_ac" / "suite_public.json").write_text(json.dumps(index, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"共 {len(index)} 道公开题。清单（不含参考方案）：bench_out_ac/suite_public.json。key 在 bench_out_ac/keys/，不进仓库。")


def cmd_holdout(a):
    priv, master = private_dir(), secret("master_seed")
    RC, COL = _load("ac_recompute"), _load("ac_recompute_collect")
    pub = {x["number"]: x for x in json.loads((ROOT / "bench_out_ac" / "suite_public.json").read_text(encoding="utf-8"))}
    if a.number not in pub:
        raise SystemExit(f"第 {a.number} 道公开题空缺，没有配对的保留题")
    p, tid = pub[a.number], S.holdout_id(a.number)
    work = priv / "holdout" / tid
    work.mkdir(parents=True, exist_ok=True)
    rec_file = work / "record.json"
    rec = json.loads(rec_file.read_text(encoding="utf-8")) if rec_file.exists() else dict(task_id=tid, paired_with=p["task_id"], tries=[], selected=None)
    logf = open(work / "solve.log", "a", encoding="utf-8")
    log = lambda s: (logf.write(s + "\n"), logf.flush())
    done = {t["k"] for t in rec["tries"]}
    for k in range(S.MAX_TRIES):
        if rec["selected"] is not None:
            break
        if k in done:
            continue
        seed, tdir = S.derive_seed(master, tid, k), work / f"try_{k:02d}"
        pdir = tdir / f"L{p['level']:.2f}"
        info = S.make_instance(pdir / f"bus{p['bus']:02d}" / "instance", tid, p["bus"], p["level"], seed=seed)      # 同一个种子每次生成的数据相同，中断后重来不影响已存的求解结果
        S.make_instance(pdir / "background" / "instance", tid, p["bus"], p["level"], seed=seed)
        ns = SimpleNamespace(level=p["level"], bus=p["bus"], out=str(tdir), workers=a.workers, methods=["nlp", "slp"])
        RC.background(ns, log)
        bg = json.loads((pdir / "background" / "background.json").read_text(encoding="utf-8"))["compliant_plan_found"]
        bj = None
        if bg:
            RC.position(ns, log)
            bj = json.loads((pdir / f"bus{p['bus']:02d}" / "bus.json").read_text(encoding="utf-8"))
        ok, why = S.holdout_verdict(p["kind"], p["physical_class"], bj, bg, COL.classify) if bj is not None else (False, "背景电网在 0 MW 时没有找到合规方案")
        rec["tries"].append(dict(k=k, passed=ok, reason=why, totals=info))
        if ok:
            rec["selected"] = k
        rec_file.write_text(json.dumps(rec, ensure_ascii=False, indent=1), encoding="utf-8")
        print(f"{tid} 第 {k + 1} 个候选种子：{'通过' if ok else '未通过'}{'（' + why + '）' if why else ''}", flush=True)
    if rec["selected"] is None:
        print(f"{tid}：{S.MAX_TRIES} 个候选种子都没有通过，这道保留题空缺。")
        return
    k = rec["selected"]
    src = work / f"try_{k:02d}" / f"L{p['level']:.2f}" / f"bus{p['bus']:02d}"
    bj = json.loads((src / "bus.json").read_text(encoding="utf-8"))
    tdir = priv / "tasks" / tid
    if tdir.exists():
        shutil.rmtree(tdir)
    shutil.copytree(src / "instance", tdir)
    S.write_prompt(tdir, "（在原始算例基础上调整后的数值）")
    c = bj["problems"]["C"]
    cls = COL.classify(bj["GV"], bj["GQ"], bj["GB"]) if bj["classifiable"] else None
    S.write_key(priv / "keys" / f"{tid}.json", tdir, dict(dc_mw=c["dc_mw"], plan=c["plan"], method=c["from_run"][0], start=c["from_run"][1]),
                category=p["category"], public=False, physical_class=cls,
                notes=dict(level=p["level"], paired_with=p["task_id"], seed_index=k, recompute=dict(versions=bj["versions"], checks=c["checks"], rounds=c["rounds"], n_good=c["n_good"]),
                           five=dict(A=bj["A_dc_n1"], **{x: bj["problems"][x]["dc_mw"] for x in ("C", "CV", "CQ", "B")})))
    S.write_sandbox(tdir, priv / "sandbox" / tid, forbidden=(f"{c['dc_mw']:.1f}", f"{c['dc_mw']:.2f}"))
    print(f"{tid}：取第 {k + 1} 个候选种子。题目、key、隔离副本都在不公开目录里。")


def frozen_entry(key: dict) -> dict:
    """一道题在冻结记录里的条目：题目文件的哈希、冻结参考方案的哈希、通过门槛、题面规则的哈希。不含任何可还原出方案或容量的内容。"""
    sha = lambda x: hashlib.sha256(json.dumps(x, sort_keys=True).encode()).hexdigest()
    return dict(task_id=key["task_id"], files=key["hashes"], reference_sha256=sha(key["reference_frozen"]), pass_ratio=key["pass_ratio"], rules_sha256=sha(key["rules"]))


def compute_commitment(priv: Path, salt: str, root: Path = None):
    """由现在磁盘上的 key 重新算出冻结记录。commit 子命令用它生成文件，启动检查用它与已提交的文件比对。
    返回 (可以公开的冻结记录, 公开题条目, 保留题条目)。保留题只以"条目清单加不公开随机串"的哈希出现；
    公开题的冻结参考方案和通过门槛也以同样的方式绑定（参考方案在试验完成之前不公开，所以也不能明文出现）。"""
    root = root or ROOT
    pub = json.loads((root / "bench_out_ac" / "suite_public.json").read_text(encoding="utf-8"))
    pl = [frozen_entry(json.loads((root / "bench_out_ac" / "keys" / f"{x['task_id']}.json").read_text(encoding="utf-8"))) for x in pub]
    hl = [frozen_entry(json.loads(kf.read_text(encoding="utf-8"))) for kf in sorted((priv / "keys").glob("AC5*.json"))]
    c = S.commitment({x["task_id"]: x["files"] for x in pub}, hl, salt)
    canon = json.dumps(sorted(pl, key=lambda x: x["task_id"]), sort_keys=True, ensure_ascii=False)
    c["public_reference_commitment"] = hashlib.sha256((salt + "|" + canon).encode()).hexdigest()
    c["n_public"] = len(pl)
    return c, pl, hl


def cmd_commit(a):
    priv, salt = private_dir(), secret("commit_salt")
    c, pl, hl = compute_commitment(priv, salt)
    (priv / "holdout_list.json").write_text(json.dumps(hl, ensure_ascii=False, indent=1), encoding="utf-8")       # 日后出示它和随机串即可验证
    (priv / "public_list.json").write_text(json.dumps(pl, ensure_ascii=False, indent=1), encoding="utf-8")
    out = ROOT / "bench_out_ac" / "suite_commitment.json"
    out.write_text(json.dumps(c, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"公开题 {c['n_public']} 道、保留题 {c['n_holdout']} 道。可以提交到仓库的文件：{out.relative_to(ROOT)}（不含保留题的任何数据，也不含任何参考方案）。")


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("public")
    p.add_argument("--results", default=str(ROOT / "results" / "ac_recompute"))
    h = sub.add_parser("holdout")
    h.add_argument("--number", type=int, required=True)
    h.add_argument("--workers", type=int, default=8)
    sub.add_parser("commit")
    a = ap.parse_args()
    dict(public=cmd_public, holdout=cmd_holdout, commit=cmd_commit)[a.cmd](a)


if __name__ == "__main__":
    main()
