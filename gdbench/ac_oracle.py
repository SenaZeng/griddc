"""参考解的求解流程（文档 13 第 2 节）。

两种方法：slp（逐次线性规划，完整潮流的有限差分）和 nlp（自写潮流，解析导数）。
每次求解之后重启；重启总是从历史最好的、经完整潮流检查可行的方案出发。
方案只要求满足原始限额，不借用正式校验容差；求解时留极小缓冲（电压 1e-5 标幺，功率 1e-3 MW/Mvar/MVA）。
"""
import time

import numpy as np

from .acnlp import FastAC
from .acopt import ACModel

MARGIN = 0.001            # 归一化单位：电压按 0.01 标幺、功率按 1，所以对应电压 1e-5 标幺、功率 1e-3
MAX_RESTART = 10
STARTS = ("flat", "orig", "random:1", "random:2", "random:3")
RELAX = {None: {}, "v": dict(relax_v=True), "q": dict(relax_q=True), "vq": dict(relax_vq=True)}
VMODE = {None: "full", "v": "relaxed_v", "q": "relaxed_q", "vq": "relaxed_vq"}


def stop_threshold(c: float) -> float:
    t = max(0.01, 5e-5 * c)
    return min(t, 1e-3 * c) if 0 < c < 10 else t


def start_point(m: ACModel, name: str) -> np.ndarray:
    x = m.x0()
    x[0] = 0.0
    if name == "flat":
        x[1 + m.ng:] = 1.0
    elif name.startswith("random:"):
        rng = np.random.default_rng(int(name.split(":")[1]))
        x[1:1 + m.ng] = m.ub[1:1 + m.ng] * rng.uniform(0.5, 1.0, m.ng)
        x[1 + m.ng:] = rng.uniform(m.lb[-1], m.ub[-1], m.ng + 1)
    elif name != "orig":
        raise ValueError(name)
    return x


def certify(m: ACModel, x) -> tuple:
    """用完整潮流逐情形检查。可行的条件：全部收敛，且没有任何量超出原始限额（不借用容差）。"""
    w, det, failed = m.violations(np.asarray(x, float))
    return (not failed) and w <= 0.0, float(w), len(failed)


def one_solve(m: ACModel, fast: FastAC, method: str, x, log):
    if method == "slp":
        best, _ = m.slp(np.asarray(x, float), iters=40, margin=MARGIN, accept=0.0, log=lambda s: None)
        return None if best is None else best[0]
    if method == "nlp":
        return fast.nlp(x, margin=MARGIN, log=log)[0]
    raise ValueError(method)


def solve_with_restarts(m: ACModel, fast: FastAC, method: str, x0, log=lambda s: None, max_restart=MAX_RESTART) -> dict:
    best, hist, small, converged, t0 = None, [], 0, False, time.time()
    for r in range(max_restart + 1):
        x = one_solve(m, fast, method, x0 if best is None else best["x"], log)
        ok, w, nf = (False, None, None) if x is None else certify(m, x)
        if ok and (best is None or x[0] > best["dc"] + 1e-9):
            gain = float(x[0] - best["dc"]) if best else float("inf")
            best = dict(x=np.array(x, float), dc=float(x[0]), worst=w)
            outcome = "improved"
        else:
            gain, outcome = 0.0, ("no_gain" if ok else "failed")
        hist.append(dict(round=r, outcome=outcome, dc=None if x is None else float(x[0]), worst=w, gain=None if gain == float("inf") else gain))
        log(f"  [{method}] 第 {r} 次：{outcome}，容量 {'-' if x is None else format(x[0], '.4f')}，最坏越限 {w}")
        if best is None:
            break                                         # 第一次就没有得到可行方案，重启没有出发点
        if r >= 1:
            small = small + 1 if gain < stop_threshold(best["dc"]) else 0
            if small >= 2:
                converged = True
                break
    out = dict(method=method, found=best is not None, converged=converged, restarts=len(hist) - 1, history=hist, seconds=round(time.time() - t0, 1))
    if best is not None:
        out.update(dc_mw=best["dc"], worst=best["worst"], plan=m.unpack(best["x"]))
    return out


def run(task_dir, relax=None, method="nlp", start="flat", extra_plans=(), bus=None, workers=1, log=lambda s: None) -> dict:
    """一次求解（一种方法、一个初值）。extra_plans 是可以作为候选初值的已有方案（嵌套的对照问题用）：
    先检查它们在本问题下是否可行，取其中容量最大的可行者与指定初值的结果比较，两条路都走完再取好的。"""
    m = ACModel.from_dir(task_dir, bus=bus, **RELAX[relax])
    m.workers = workers
    fast = FastAC(m)
    res = solve_with_restarts(m, fast, method, start_point(m, start), log)
    res.update(start=start, relax=relax, bus=m.bus)
    seeds = []
    for p in extra_plans:
        x = m.pack(p)
        if certify(m, x)[0]:
            seeds.append(x)
    if seeds:
        x = max(seeds, key=lambda v: v[0])
        alt = solve_with_restarts(m, fast, method, x, log)
        res["from_seed"] = dict(found=alt["found"], converged=alt["converged"], dc_mw=alt.get("dc_mw"), seed_dc=float(x[0]), restarts=alt["restarts"])
        if alt["found"] and (not res["found"] or alt["dc_mw"] > res["dc_mw"]):
            keep = dict(start=res["start"], relax=relax, bus=m.bus, from_seed=res["from_seed"], own_start=dict(found=res["found"], dc_mw=res.get("dc_mw"), converged=res["converged"]))
            res = dict(alt, **keep)
    return res


def acceptance(results: list) -> dict:
    """文档 13 第 2 节的验收。results 是同一问题下各方法、各初值的结果。只有"可行且达到停止条件"的结果才算数。"""
    good = [r for r in results if r.get("found") and r.get("converged") and r.get("verified", True)]
    by = {k: sorted((r["dc_mw"] for r in good if r["method"] == k), reverse=True) for k in ("slp", "nlp")}
    allv = sorted((r["dc_mw"] for r in good), reverse=True)
    best = allv[0] if allv else None
    rel = lambda a, b: abs(a - b) / max(abs(a), 1e-9)
    checks = dict(
        each_method_two_feasible=all(len(v) >= 2 for v in by.values()),
        methods_agree_0p2pct=all(by.values()) and rel(by["slp"][0], by["nlp"][0]) <= 0.002,
        six_of_all_feasible=len(allv) >= 6,
        best_vs_third_0p2pct=len(allv) >= 3 and rel(allv[0], allv[2]) <= 0.002,
    )
    return dict(passed=all(checks.values()), checks=checks, best=best, best_by_method={k: (v[0] if v else None) for k, v in by.items()},
                n_good=len(allv), n_planned=len(results), not_converged=sum(1 for r in results if r.get("found") and not r.get("converged")))
