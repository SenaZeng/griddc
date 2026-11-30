"""39 条母线的五项容量重算（文档 13 第 2、3 节；开工顺序第 4 条）。一次处理一个"负荷水平 + 接入母线"。

对一个位置依次求四个交流问题：C（完整规则）、CV（放开电压）、CQ（放开无功）、B（两者都放开），再算直流 N-1 容量 A。
每个问题：两种方法（nlp、slp）各 5 个初值，共 10 次；每个结果由两套校验器按相应模式合并判定；按文档 13 第 2 节验收。
嵌套：求 CV、CQ 时把 C 的最好方案作为候选初值之一；求 B 时把 C、CV、CQ 的最好方案都作为候选初值。
验收不通过时整体重算一次，初值数目加倍（执行定义见文档 23）。仍不通过的：C 则该位置不作候选；对照问题则该位置不参加物理分类。

每次求解的结果单独存一个文件，已有的跳过，作业中断后可以接着跑。不调用任何模型。

用法：
  python scripts/ac_recompute.py --level 0.90 --bus 27 --out results/ac_recompute [--workers 8] [--methods nlp slp]
  python scripts/ac_recompute.py --level 0.93 --background --out results/ac_recompute      # 只查 0 MW 时背景电网有没有合规方案
"""
import argparse
import json
import platform
import subprocess
import sys
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from gdbench import ac_oracle as O                         # noqa: E402
from gdbench.ac_dc_capacity import dc_n1_capacity          # noqa: E402
from gdbench.ac_dual import DualVerifier                   # noqa: E402
from gdbench.ac_instance import write_ac_instance          # noqa: E402
from gdbench.acnlp import FastAC                           # noqa: E402
from gdbench.acopt import ACModel                          # noqa: E402

PROBLEMS = (("C", None, ()), ("CV", "v", ("C",)), ("CQ", "q", ("C",)), ("B", "vq", ("C", "CV", "CQ")))
EXTRA_STARTS = ("random:4", "random:5", "random:6", "random:7", "random:8")       # 第二轮（初值加倍）补充的 5 个
NEST_TOL = 0.01                                                                   # 嵌套关系检查允许的数值误差（MW）


def versions():
    import pandapower
    import scipy
    git = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=ROOT, capture_output=True, text=True).stdout.strip()
    return dict(python=platform.python_version(), numpy=np.__version__, scipy=scipy.__version__, pandapower=pandapower.__version__, machine=platform.node(), git=git)


def acceptance(results, n_starts):
    """文档 13 第 2 节的验收。第一轮（每种方法 5 个初值，共 10 个结果）直接用参考解程序里的同一个函数。
    第二轮（每种方法 10 个初值，共 20 个结果）按文档 23 的执行定义：只把"至少 6 个可行"按比例改为"至少 12 个"，其余三条不变。"""
    acc = O.acceptance(results)
    if n_starts > len(O.STARTS):
        acc["checks"]["six_of_all_feasible"] = acc["n_good"] >= 12
        acc["passed"] = all(acc["checks"].values())
    return acc


def solve_problem(d, name, relax, seeds, a, dual, log):
    """一个问题的全部求解。返回 (验收结果, 各次结果, 轮次)。"""
    pdir = Path(d).parent
    results, starts, rounds = [], list(O.STARTS), 1
    while True:
        for method in a.methods:
            for start in starts:
                f = pdir / f"{name}_{method}_{start.replace(':', '')}.json"
                if f.exists():
                    r = json.loads(f.read_text(encoding="utf-8"))
                else:
                    t0 = time.time()
                    r = O.run(d, relax=relax, method=method, start=start, extra_plans=seeds, workers=a.workers, log=lambda s: None)
                    if r["found"]:
                        v = dual.verify(r["plan"], mode=O.VMODE[relax])
                        r.update(verified=v["status"] == "feasible", dual_status=v["status"], dual_max_diff=v.get("max_diff"))
                    r["wall_seconds"] = round(time.time() - t0, 1)
                    f.write_text(json.dumps(r, indent=1, default=float), encoding="utf-8")
                if not any(x["method"] == r["method"] and x["start"] == r["start"] for x in results):
                    results.append(r)
                log(f"   {name:2s} {method:3s} {start:9s} 找到 {r['found']}  达到停止条件 {r['converged']}  容量 {r.get('dc_mw', float('nan')):.4f}  "
                    f"两套校验 {r.get('dual_status', '-')}  {r['wall_seconds']} 秒")
        acc = acceptance(results, len(starts))
        if acc["passed"] or rounds == 2 or set(a.methods) != {"nlp", "slp"}:
            return acc, results, rounds
        log(f"   {name}：验收不通过 {acc['checks']}，整体重算一次，初值加倍")
        starts, rounds = list(O.STARTS) + list(EXTRA_STARTS), 2


def best_of(results):
    good = [r for r in results if r.get("found") and r.get("converged") and r.get("verified")]
    return max(good, key=lambda r: r["dc_mw"]) if good else None


def position(a, log):
    pdir = Path(a.out) / f"L{a.level:.2f}" / f"bus{a.bus:02d}"
    d = pdir / "instance"
    if not (d / "task_ac.json").exists():
        write_ac_instance(d, a.bus, dict(load_level=a.level))
    dual = DualVerifier(d)
    out, plans = dict(level=a.level, bus=a.bus, versions=versions(), methods=a.methods, problems={}), {}
    for name, relax, uses in PROBLEMS:
        seeds = [plans[u] for u in uses if u in plans]
        acc, results, rounds = solve_problem(d, name, relax, seeds, a, dual, log)
        b = best_of(results)
        if b is not None:
            plans[name] = b["plan"]
        out["problems"][name] = dict(accepted=acc["passed"], checks=acc["checks"], rounds=rounds, n_good=acc["n_good"], n_planned=acc["n_planned"],
                                     not_converged=acc["not_converged"], best_by_method=acc["best_by_method"],
                                     dc_mw=None if b is None else b["dc_mw"], plan=None if b is None else b["plan"],
                                     from_run=None if b is None else [b["method"], b["start"]],
                                     runs=[dict(method=r["method"], start=r["start"], found=r["found"], converged=r["converged"], dc_mw=r.get("dc_mw"),
                                                dual_status=r.get("dual_status"), restarts=r.get("restarts"), wall_seconds=r.get("wall_seconds")) for r in results])
        log(f"   {name}：验收{'通过' if acc['passed'] else '不通过'}，最好 {'-' if b is None else format(b['dc_mw'], '.4f')} MW，第 {rounds} 轮")
    v = {k: out["problems"][k]["dc_mw"] for k in ("C", "CV", "CQ", "B")}
    have = all(x is not None for x in v.values())
    out["nesting_ok"] = bool(have and v["B"] >= v["CV"] - NEST_TOL and v["CV"] >= v["C"] - NEST_TOL and v["B"] >= v["CQ"] - NEST_TOL and v["CQ"] >= v["C"] - NEST_TOL)
    out["A_dc_n1"] = dc_n1_capacity(d)
    out["candidate"] = bool(out["problems"]["C"]["accepted"] and (v["C"] or 0) > 0)
    out["classifiable"] = bool(out["candidate"] and out["nesting_ok"] and all(out["problems"][k]["accepted"] for k in ("CV", "CQ", "B")))
    if out["candidate"] and have:
        out.update(GV=(v["CV"] - v["C"]) / v["C"], GQ=(v["CQ"] - v["C"]) / v["C"], GB=(v["B"] - v["C"]) / v["C"])
    (pdir / "bus.json").write_text(json.dumps(out, indent=1, default=float), encoding="utf-8")
    log(f"== 负荷水平 {a.level:.2f} 母线 {a.bus}：C {v['C']}  CV {v['CV']}  CQ {v['CQ']}  B {v['B']}  A {out['A_dc_n1']:.4f}；"
        f"候选 {out['candidate']}，嵌套 {out['nesting_ok']}，可分类 {out['classifiable']}")


def background(a, log):
    """数据中心新增负荷为 0 MW 时，背景电网有没有经两套校验确认的合规方案。与接入母线无关。"""
    pdir = Path(a.out) / f"L{a.level:.2f}" / "background"
    d = pdir / "instance"
    if not (d / "task_ac.json").exists():
        write_ac_instance(d, 27, dict(load_level=a.level))
    m, dual = ACModel.from_dir(d), DualVerifier(d)
    fast, tries, found = FastAC(m), [], None
    for start in O.STARTS:
        x, _ = fast.nlp(O.start_point(m, start), margin=O.MARGIN, fix_dc=0.0)
        plan = m.unpack(x)
        plan["dc_mw"] = 0.0
        st = dual.verify(plan)["status"]
        tries.append(dict(start=start, dual_status=st))
        log(f"   负荷水平 {a.level:.2f}，0 MW，初值 {start}：{st}")
        if st == "feasible":
            found = plan
            break
    res = dict(level=a.level, compliant_plan_found=found is not None, plan=found, tries=tries, versions=versions())
    (pdir / "background.json").write_text(json.dumps(res, indent=1, default=float), encoding="utf-8")
    log(f"== 负荷水平 {a.level:.2f} 背景电网：{'找到了合规方案' if found else '没有找到合规方案（这不是不可行的证明）'}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--level", type=float, required=True)
    ap.add_argument("--bus", type=int)
    ap.add_argument("--background", action="store_true")
    ap.add_argument("--out", default=str(ROOT / "results" / "ac_recompute"))
    ap.add_argument("--workers", type=int, default=1)
    ap.add_argument("--methods", nargs="+", default=["nlp", "slp"])
    a = ap.parse_args()
    log = lambda s: print(s, flush=True)
    log(str(versions()))
    if a.background:
        background(a, log)
    else:
        if a.bus is None:
            raise SystemExit("需要 --bus")
        position(a, log)


if __name__ == "__main__":
    main()
