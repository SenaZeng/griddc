"""标准答案的自检：每道题的标准答案都必须通过独立校验器，才允许出题。

校验器只提供"检查"和由 pandapower.rundcpp 得到的单位响应。
规则 B 的容量上界需要一次优化，这里用校验器的单位响应另建一个线性规划来对照，
它与 oracle 的建模路径不同（oracle 用 PTDF 和开断分布因子，并按母线聚合机组）。
"""
import csv
import shutil
import tempfile
from pathlib import Path

import numpy as np
from scipy.optimize import linprog

from . import oracle
from .verifier import Verifier


def rule_b_capacity_from_verifier(v: Verifier, bus: int, n1: bool) -> float:
    """单时刻、规则 B 的最大容量：变量是每台机组的出力和数据中心功率。"""
    assert len(v.h) == 1
    gids = list(v.gens)
    ng = len(gids)
    load = v.h[0] * v.peak
    G = np.zeros((len(v.buses), ng))
    for j, gid in enumerate(gids):
        G[v.bpos[v.gens[gid][0]], j] = 1.0
    e = np.zeros(len(v.buses))
    e[v.bpos[bus]] = 1.0
    A_ub, b_ub = [], []
    for s in [None] + (v.outages() if n1 else []):
        A = v.response(s)
        lim = np.array([(v.normal if s is None else v.emerg)[b] for b in v.branches])
        keep = np.array([b != s for b in v.branches])
        base = (A @ load)[keep]
        row = np.hstack([-(A @ G)[keep], (A @ e)[keep][:, None]])  # 潮流 = base + row @ [g, p]
        A_ub += [row, -row]
        b_ub += [lim[keep] - base, lim[keep] + base]
    A_eq = np.hstack([np.ones((1, ng)), -np.ones((1, 1))])
    cost = np.zeros(ng + 1)
    cost[-1] = -1.0
    bounds = [(0.0, v.gens[g][1]) for g in gids] + [(0.0, None)]
    res = linprog(cost, A_ub=np.vstack(A_ub), b_ub=np.concatenate(b_ub), A_eq=A_eq, b_eq=[load.sum()], bounds=bounds, method="highs")
    return float(res.x[-1]) if res.status == 0 else float("nan")


def with_limits(task_dir, override: dict) -> str:
    """复制一份题目文件并修改部分支路限额，返回新目录。"""
    d = tempfile.mkdtemp()
    for name in ("network.json", "generators.csv", "load_profile.csv", "task.json"):
        shutil.copy(Path(task_dir) / name, d)
    with open(Path(task_dir) / "limits.csv") as f:
        rows = list(csv.DictReader(f))
    with open(Path(d) / "limits.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=rows[0].keys())
        w.writeheader()
        for r in rows:
            if r["branch_id"] in override:
                r["normal_mw"], r["emergency_mw"] = override[r["branch_id"]]
            w.writerow(r)
    return d


def check(task_dir, key: dict, model: oracle.Model) -> dict:
    """返回 {检查项: 是否通过或数值}，以及总体是否通过。"""
    v = Verifier(task_dir)
    q = key["params"]
    bus, n1, kind = q["bus"], q["n1"], key["kind"]
    T = len(v.h)
    rep = {}
    if kind == "rigid" and q["rule"] == "A":
        ver = v.max_rigid_by_bisection(bus, n1)
        rep["verifier_bisection_mw"] = ver
        rep["ok_matches_verifier"] = abs(ver - key["truth"]) < 1e-4
    elif kind == "rigid" and q["rule"] == "B":
        rg = oracle.rigid(model, bus, "B", n1)
        P = key["truth"] * (1 - 1e-7)
        disp = {}
        for h in model.h:
            for gid, x in model.unit_dispatch(rg["hr"].dispatch_at(float(h), P)).items():
                disp.setdefault(gid, []).append(x)
        rep["ok_dispatch_feasible"] = v.check_operation(bus, np.full(T, P), "B", n1, dispatch=disp, tol_mw=1e-3)["feasible"]
        up = rule_b_capacity_from_verifier(v, bus, n1)
        rep["independent_lp_mw"] = up
        rep["ok_matches_independent_lp"] = abs(up - key["truth"]) < 1e-3
    elif kind == "tight_set":
        ld = v.loading(bus, np.full(T, q["P"]), n1)
        got = {k for k, x in ld.items() if x >= oracle.TIGHT}
        truth = {tuple(x) if isinstance(x, list) else x for x in key["truth"]}
        rep["ok_set_matches_verifier"] = got == truth
        rep["next_loading"] = max([x for x in ld.values() if x < oracle.TIGHT], default=0.0)
        rep["ok_capacity_matches_verifier"] = abs(v.max_rigid_by_bisection(bus, n1) - q["P"]) < 1e-4
    elif kind == "sensitivity":
        d2 = with_limits(task_dir, {q["branch"]: q["new_limits"]})
        ver = Verifier(d2).max_rigid_by_bisection(bus, n1)
        rep["verifier_bisection_mw"] = ver
        rep["ok_matches_verifier"] = abs(ver - key["truth"]) < 1e-4
    else:  # flex、plan、min_phi：先核对小时裕度，再核对计划
        U = oracle.rigid(model, bus, "A", n1)["U"]
        Uv = v.hourly_max_by_bisection(bus, n1)
        rep["max_hourly_headroom_diff_mw"] = float(np.abs(U - Uv).max())
        rep["ok_headroom_matches_verifier"] = rep["max_hourly_headroom_diff_mw"] < 1e-4
        sol = key["_solution"]
        P = q["P"] if kind in ("plan", "min_phi") else key["truth"]
        phi = key["truth"] if kind == "min_phi" else q["phi"]
        ck = v.check_plan(bus, P, sol["d"], sol["r"], n1, phi + 1e-9, q["rho"], q["D"], q.get("eps"), tol_mw=1e-3)
        rep["ok_plan_feasible"] = ck["feasible"]
        if kind == "flex":
            alt = oracle.flex_lp(U, q["phi"], q["rho"], q["D"], q.get("eps"), mode="max_P", main_only=True, method="highs-ipm")
            rep["second_method_status"] = alt["status"]
            rep["ok_second_method_agrees"] = alt["status"] == 0 and abs(alt["P"] - key["truth"]) < 1e-4 * max(1, key["truth"])
            # 容量再大 0.1% 时，求解器必须明确报告不可行（状态码 2）；超时或数值失败不算
            worse = oracle.flex_lp(U, q["phi"], q["rho"], q["D"], q.get("eps"), mode="min_defer", P=key["truth"] * 1.001)
            rep["larger_status"] = worse["status"]
            rep["ok_larger_is_infeasible"] = worse["status"] == 2
        elif kind == "plan":
            alt = oracle.flex_lp(U, q["phi"], q["rho"], q["D"], q.get("eps"), mode="min_defer", P=P, method="highs-ipm")
            rep["second_method_status"] = alt["status"]
            rep["ok_second_method_agrees"] = alt["status"] == 0 and abs(alt["deferred_mwh"] - key["truth"]) < 1e-4 * max(1, key["truth"])
        else:
            worse = oracle.flex_lp(U, key["truth"] * 0.999, q["rho"], q["D"], None, mode="min_defer", P=P)
            rep["smaller_phi_status"] = worse["status"]
            rep["ok_smaller_phi_infeasible"] = worse["status"] == 2
    rep["passed"] = all(val for k, val in rep.items() if k.startswith("ok_"))
    return rep
