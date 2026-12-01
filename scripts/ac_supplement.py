"""补充分析的执行脚本：文档 17（敏感性）、文档 21（离线对照）和文档 22（容差带）。都在正式题组冻结之后运行，不调用任何模型，不参与判分。

  ladder-capacities --level 0.90   该负荷水平下已重算的每条母线的 DC-A、DC-B、DC-N0（两条路径对照、包含关系检查、DC-B 与重算表里的 A 核对）
  ladder-questions --task AC11     一道正式题：它自己电网上的三个直流量，问题二（两种补全）和问题三（固定容量的可行性求解）
  band --task AC11                 一道正式题的四档容差带
  sens --task AC11 [--workers 8]   一道正式题的敏感性分析（文档 17 的七个取值）
  finalize --task AC11             三项都做完之后，把并列报告用的内容统一写进 key：容差带的汇总，以及最佳已知可行解
                                   （只由更高的方案刷新，来源记录在案；冻结参考容量和题目文件的哈希不动）

公开题（AC1x）的结果写到 results/ac_supplement/；保留题（AC5x）的题目、key 和结果都在仓库之外的不公开目录里，屏幕上不显示任何数值。
任何一项核对不符，以非零状态退出。
"""
import argparse
import hashlib
import json
import os
import platform
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from gdbench import ac_band as B                           # noqa: E402
from gdbench import ac_sens as SENS                        # noqa: E402
from gdbench import ac_suite as S                          # noqa: E402
from gdbench import dc_ladder as D                         # noqa: E402
from gdbench.ac_grade import check_hashes                  # noqa: E402
from gdbench.ac_dual import DualVerifier                   # noqa: E402

A_TOL = 1e-6          # 新版 DC-B 与重算表里冻结的 A 必须是同一个数


def stamp():
    import numpy
    import pandapower
    import scipy
    git = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=ROOT, capture_output=True, text=True).stdout.strip()
    return dict(python=platform.python_version(), numpy=numpy.__version__, scipy=scipy.__version__, pandapower=pandapower.__version__, machine=platform.node(), git=git)


def locate(task_id):
    """返回 (题目目录, key 文件, 结果目录, 是否保留题)。"""
    if task_id.startswith("AC5"):
        priv = Path(os.environ.get("GRIDDC_PRIVATE", str(Path.home() / "griddc_private"))).resolve()
        return priv / "tasks" / task_id, priv / "keys" / f"{task_id}.json", priv / "supplement" / task_id, True
    return ROOT / "bench_out_ac" / "tasks" / task_id, ROOT / "bench_out_ac" / "keys" / f"{task_id}.json", ROOT / "results" / "ac_supplement" / task_id, False


def open_task(task_id):
    """读 key，并在做任何计算之前核对题目文件与冻结时的哈希；不一致就停止。"""
    tdir, kf, out, hidden = locate(task_id)
    key = json.loads(kf.read_text(encoding="utf-8"))
    check_hashes(tdir, key)
    return tdir, kf, out, hidden, key


def same_capacity(x, y, tol=A_TOL):
    """两个容量是不是同一个数。"没有可行容量"在一处记成 None、另一处记成 nan，都算同一种情况。"""
    none = lambda v: v is None or (isinstance(v, float) and v != v)
    if none(x) or none(y):
        return none(x) and none(y)
    return abs(x - y) <= tol


def save(path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=1, default=float), encoding="utf-8")


def cmd_capacities(a):
    res, rows, bad = Path(a.results) / f"L{a.level:.2f}", {}, []
    expect = sorted(int(b) for b in a.buses.split(",")) if a.buses != "all" else list(range(39))
    f = lambda x: "       无" if x is None else f"{x:9.3f}"
    print(f"== 负荷水平 {a.level:.2f}：直流三个量（MW）\n母线      DC-A      DC-B     DC-N0   规则 A 的情况")
    for bj in sorted(res.glob("bus*/bus.json")):
        frozen = json.loads(bj.read_text(encoding="utf-8"))
        r = D.capacities(bj.parent / "instance")
        b = r["DC_B"]["dc_mw"]
        if not same_capacity(b, frozen["A_dc_n1"]):
            r["problems"].append(f"DC-B {b} 与重算表里的 A {frozen['A_dc_n1']} 不是同一个数")
        r["instance_file_hashes"] = S.file_hashes(bj.parent / "instance")      # 这条母线算的是哪一份电网数据
        rows[frozen["bus"]] = r
        case = dict(normal="", background_violates=f"0 MW 时已越限，可行范围 {r['DC_A']['range']}", none="没有可行容量")[r["DC_A"]["case"]]
        print(f"{frozen['bus']:4d} {f(r['DC_A']['dc_mw'])} {f(b)} {f(r['DC_N0']['dc_mw'])}   {case}", flush=True)
        bad += [f"母线 {frozen['bus']}：{p}" for p in r["problems"]]
    missing, extra = sorted(set(expect) - set(rows)), sorted(set(rows) - set(expect))
    complete = not missing
    official = {b: rows[b] for b in expect if b in rows}        # 正式结果只含预期范围内的母线；范围之外的另存一栏，不混在一起
    bad = [p for p in bad if int(p.split("：")[0].split()[1]) in official]
    save(ROOT / "results" / "ac_supplement" / f"ladder_L{a.level:.2f}.json",
         dict(level=a.level, versions=stamp(), expected_buses=expect, missing_buses=missing, complete=complete, buses=official,
              outside_expected={b: rows[b] for b in extra}, problems=bad))
    print(f"\n应有 {len(expect)} 条母线，实有 {len(rows)} 条；" + ("两条路径一致、包含关系满足、DC-B 与冻结的 A 相同。" if not bad else f"有 {len(bad)} 处不符："))
    for p in bad:
        print("  ", p)
    if extra:
        print(f"   另有不在预期范围内的母线 {extra}：没有计入正式结果，另存在 outside_expected 一栏")
    if missing:
        print(f"   结果不完整：缺少母线 {missing}。这份结果不能作为该负荷水平的正式结果。")
    if bad or missing:
        raise SystemExit(1)


def cmd_questions(a):
    tdir, kf, out, hidden, key = open_task(a.task)
    ref, frozen = key["reference_frozen"]["plan"], float(key["reference_frozen"]["dc_mw"])
    dual, say = DualVerifier(tdir), (lambda s: None) if hidden else (lambda s: print(s, flush=True))
    caps = D.capacities(tdir)
    a_frozen = (key.get("notes") or {}).get("five", {}).get("A")
    if a_frozen is not None and not same_capacity(caps["DC_B"]["dc_mw"], a_frozen):
        caps["problems"].append("DC-B 与出题时记下的 A 不是同一个数")
    res = dict(task_id=a.task, versions=stamp(), task_file_hashes=key["hashes"], frozen_reference_mw=frozen, capacities=caps, questions={})
    say(f"== {a.task}：DC-A {caps['DC_A']['dc_mw']}（{caps['DC_A']['case']}），DC-B {caps['DC_B']['dc_mw']}，DC-N0 {caps['DC_N0']['dc_mw']}；冻结参考容量 {frozen:.4f}")
    for name in ("DC_A", "DC_B"):
        dc, p = caps[name]["dc_mw"], caps[name].get("p_mw")
        if dc is None or p is None:
            res["questions"][name] = dict(applicable=False)
            say(f"   {name}：没有可行容量，问题二、三不适用")
            continue
        q2 = D.completions(tdir, dual, dc, p, ref)
        q3 = D.fixed_capacity(tdir, dual, dc, ref, frozen, log=say)
        res["questions"][name] = dict(applicable=True, dc_mw=dc, ratio_to_reference=dc / frozen, q2=q2, q3=q3)
        for k, v in q2.items():
            say(f"   {name} 问题二 {k}：{v['status']}，共同确认的越限 {v['n_common']} 项 {v['violation_kinds']}，平衡机多出 {v.get('slack_p_extra')}")
        say(f"   {name} 问题三：{q3['wording']}" + ("；高于冻结参考值，另记为最佳已知可行解" if q3["above_frozen_reference"] else ""))
    save(out / "ladder.json", res)
    print(f"{a.task}：离线对照完成，" + ("结果在不公开目录里。" if hidden else f"结果在 {out / 'ladder.json'}。") + ("" if caps["ok"] and not caps["problems"] else " 有核对不符，见结果文件。"))
    if caps["problems"]:
        if not hidden:
            for p in caps["problems"]:
                print("  ", p)
        raise SystemExit(1)


def cmd_band(a):
    tdir, kf, out, hidden, key = open_task(a.task)
    ref, frozen = key["reference_frozen"]["plan"], float(key["reference_frozen"]["dc_mw"])
    r = B.band(tdir, DualVerifier(tdir), ref, frozen, log=(lambda s: None) if hidden else (lambda s: print(s, flush=True)))
    r.update(task_id=a.task, versions=stamp(), task_file_hashes=key["hashes"])
    save(out / "band.json", r)
    if not hidden:
        for x in r["levels"]:
            print(f"   缓冲 {x['level']:+.3f}：{x['dc_mw']} MW，来自 {x['source']}，合并判定 {x['status']}，最小余量 {x['margin']}")
        print(f"   带宽 {r['width_mw']} MW，相对 {r['width_rel']}；{'达到 0.5%，单独标出' if r['flagged'] else '不到 0.5%'}；四档不减 {r['monotone']}")
        for n in r["notes"]:
            print("   注：", n)
    print(f"{a.task}：容差带完成，" + ("结果在不公开目录里。" if hidden else f"结果在 {out / 'band.json'}。"))


def cmd_sens(a):
    tdir, kf, out, hidden, key = open_task(a.task)
    ref, frozen = key["reference_frozen"]["plan"], float(key["reference_frozen"]["dc_mw"])
    say = (lambda s: None) if hidden else (lambda s: print(s, flush=True))
    r = SENS.sensitivity(tdir, ref, frozen, out / "sens_variants", workers=a.workers, log=say)      # 改动后的题目目录跟结果放在一起（保留题时在不公开目录里）
    r.update(task_id=a.task, versions=stamp(), task_file_hashes=key["hashes"])
    save(out / "sens.json", r)
    if not hidden:
        print(f"   基准（冻结参考容量）：{frozen:.4f} MW")
        for name, row in r["cases"].items():
            print(f"   {row['label']}：" + (f"{row['dc_mw']:.4f} MW（{100 * row['change_rel']:+.1f}%），接近或达到限额的约束 {row['binding_kinds']}" if row["found"] else row["wording"]))
        for n in r["notes"] + r["problems"]:
            print("   注：", n)
    print(f"{a.task}：敏感性分析完成，" + ("结果在不公开目录里。" if hidden else f"结果在 {out / 'sens.json'}。") + ("" if r["ok"] else " 有核对不符，见结果文件。"))
    if not r["ok"]:
        raise SystemExit(1)


def cmd_finalize(a):
    """把补充分析里并列报告用的内容统一写进 key。各项分析自己不改 key，只在这里改，免得互相覆盖。"""
    tdir, kf, out, hidden, key = open_task(a.task)
    frozen_before, hashes_before = json.dumps(key["reference_frozen"], sort_keys=True), dict(key["hashes"])
    dual, updates = DualVerifier(tdir), []
    bf, lf, sf = out / "band.json", out / "ladder.json", out / "sens.json"
    cands, frozen, git = [], float(key["reference_frozen"]["dc_mw"]), stamp()["git"]
    # 两份结果文件都要在，而且都必须是针对当前这道冻结的题算出来的：题号、题目文件的哈希、冻结参考容量逐项核对。
    # 只核对题目文件是不够的——结果文件可能是早先另一版电网留下的。
    loaded = {}
    for name, f in (("容差带", bf), ("离线对照", lf), ("敏感性", sf)):
        if not f.is_file():
            raise SystemExit(f"{a.task}：还没有{name}的结果，不能做正式汇总")
        r = json.loads(f.read_text(encoding="utf-8"))
        why = ("题号不符" if r.get("task_id") != a.task else "题目文件的哈希与当前冻结的题目不符" if r.get("task_file_hashes") != key["hashes"]
               else "冻结参考容量不符" if abs(float(r.get("frozen_reference_mw", float("nan"))) - frozen) > 1e-9 else None)
        if why:
            raise SystemExit(f"{a.task}：{name}的结果文件不是针对当前这道题的（{why}），拒绝汇总。请重新运行该项分析。")
        loaded[name] = (r, hashlib.sha256(f.read_bytes()).hexdigest())
    if loaded["离线对照"][0]["capacities"]["problems"]:
        raise SystemExit(f"{a.task}：离线对照有核对不符的记录，不能用于正式汇总")
    if loaded["敏感性"][0]["problems"]:
        raise SystemExit(f"{a.task}：敏感性分析有核对不符的记录，不能用于正式汇总")
    r, sha = loaded["敏感性"]
    trace_s = dict(git=git, result_git=r["versions"].get("git"), file="sens.json", sha256=sha)
    for b in r.get("better_than_frozen", []):                  # 约束收紧后找到的、在基准规则下也合规且更高的方案
        cands.append((b["plan"], f"敏感性：{b['case']}", trace_s))
    if bf.is_file():
        r, sha = loaded["容差带"]
        trace_b = dict(git=git, result_git=r["versions"].get("git"), file="band.json", sha256=sha)
        key["band"] = dict(levels={f"{x['level']:+.3f}": x["dc_mw"] for x in r["levels"]}, width_mw=r["width_mw"], width_rel=r["width_rel"], flagged=r["flagged"],
                           best_known_nominal_mw=r["best_known_nominal_mw"], best_known_nominal_any_mw=r["best_known_nominal_any_mw"],
                           best_known_accepted_mw=r["best_known_accepted_mw"], versions=r["versions"])
        if r.get("best_known_nominal_any"):
            cands.append((r["best_known_nominal_any"]["plan"], f"容差带：{r['best_known_nominal_any']['source']}", trace_b))
    if lf.is_file():
        r, sha = loaded["离线对照"]
        trace_l = dict(git=git, result_git=r["versions"].get("git"), file="ladder.json", sha256=sha)
        for name, q in r["questions"].items():
            if q.get("applicable") and q["q3"]["found"]:
                cands.append((q["q3"]["plan"], f"离线对照问题三：容量固定在 {name}", trace_l))
    for plan, src, trace in sorted(cands, key=lambda c: float(c[0]["dc_mw"])):
        # 容量只取方案自身的数据中心功率，不用结果文件里另外写着的数。口径：满足名义约束，且两套校验器合并判定为合规，在这里重新确认一遍。
        c = B.confirm(tdir, dual, plan)
        if B.level_ok(c, 0.0) and S.update_best_known(key, float(plan["dc_mw"]), plan, src, trace=trace):
            updates.append(src)
    key["supplement_finalized"] = dict(git=git, band_sha256=loaded["容差带"][1], ladder_sha256=loaded["离线对照"][1], sens_sha256=loaded["敏感性"][1])
    assert json.dumps(key["reference_frozen"], sort_keys=True) == frozen_before and key["hashes"] == hashes_before
    save(kf, key)
    best = key.get("reference_best_known") or key["reference_frozen"]
    print(f"{a.task}：key 已更新并列报告用的内容。" + ("" if hidden else f"容差带{'已' if bf.is_file() else '未'}写入；最佳已知可行解 {best['dc_mw']:.4f} MW"
                                                    + (f"，本次由【{updates[-1]}】刷新" if updates else "，本次没有刷新") + "。"))


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("ladder-capacities")
    c.add_argument("--level", type=float, required=True)
    c.add_argument("--results", default=str(ROOT / "results" / "ac_recompute"))
    c.add_argument("--buses", default="all", help="应当有结果的母线：all（39 条）或用逗号分开的编号，例如 27")
    q = sub.add_parser("ladder-questions")
    q.add_argument("--task", required=True)
    b = sub.add_parser("band")
    b.add_argument("--task", required=True)
    sn = sub.add_parser("sens")
    sn.add_argument("--task", required=True)
    sn.add_argument("--workers", type=int, default=1)
    fz = sub.add_parser("finalize")
    fz.add_argument("--task", required=True)
    a = ap.parse_args()
    {"ladder-capacities": cmd_capacities, "ladder-questions": cmd_questions, "band": cmd_band, "sens": cmd_sens, "finalize": cmd_finalize}[a.cmd](a)


if __name__ == "__main__":
    main()
