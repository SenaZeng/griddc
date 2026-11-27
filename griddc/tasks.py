"""把配置展开成任务列表，并执行单个任务。

最小计算单元 = 一条母线 + 一种发电规则。集群上每个任务是作业阵列里的一个元素。
任务内部再遍历柔性参数（eps、phi、rho、deadline_h）的全部组合，每个组合输出一行结果。
这样安排是因为最费时的两步（小时裕度、交流修正）只与母线和发电规则有关，算一次即可复用。
"""
import itertools
import json
import time
from pathlib import Path

import numpy as np
import yaml

from . import ac, capacity, network


def load_config(path) -> dict:
    with open(path, encoding="utf-8") as f:
        return yaml.safe_load(f)


def expand_tasks(cfg: dict) -> list:
    g = cfg["grid"]
    buses = g["buses"]
    if buses == "all":
        buses = [int(b) for b in network.load_net(cfg).bus.index]
    rules = g.get("dispatch", ["proportional"])
    return [dict(task_id=i, bus=int(b), dispatch=str(r)) for i, (b, r) in enumerate(itertools.product(buses, rules))]


def flex_combos(cfg: dict) -> list:
    g = cfg["grid"]
    return [dict(eps=float(e), phi=float(p), rho=float(r), deadline_h=float(d))
            for e, p, r, d in itertools.product(g["eps"], g["phi"], g["rho"], g["deadline_h"])]


def results_dir(cfg: dict) -> Path:
    return Path(cfg["paths"]["results"]) / cfg["name"]


def _gain(flex: float, rigid: float):
    return round(100 * (flex / rigid - 1), 2) if rigid > 1e-6 else None


class _FlexSolver:
    """柔性容量求解，带一个省时间的做法：

    先不限制年度推迟预算解一次，得到"容量最大时实际需要推迟多少电量"。
    如果某个预算 eps 不小于这个需要量，预算就不起作用，直接复用这个解；
    只有预算真的卡住时才重新求解（此时用内点法，耗时更稳定）。
    """

    def __init__(self, U: np.ndarray):
        self.U = U
        self.free = {}   # (phi, rho, deadline_h) -> 不限预算时的解
        self.done = {}   # (eps, phi, rho, deadline_h) -> 解

    def unconstrained(self, phi: float, rho: float, deadline_h: float) -> dict:
        key = (phi, rho, deadline_h)
        if key not in self.free:
            self.free[key] = capacity.flexible_capacity(self.U, 1.0, phi, rho, deadline_h)
        return self.free[key]

    def solve(self, eps: float, phi: float, rho: float, deadline_h: float) -> dict:
        free = self.unconstrained(phi, rho, deadline_h)
        if free["deferred_share"] <= eps + 1e-9:
            return free
        key = (eps, phi, rho, deadline_h)
        if key not in self.done:
            self.done[key] = capacity.flexible_capacity(self.U, eps, phi, rho, deadline_h, method="highs-ipm")
        return self.done[key]


def run_task(cfg: dict, task: dict, bg: dict = None) -> dict:
    t0 = time.time()
    bg = bg if bg is not None else network.load_background(cfg)
    h = bg["h"]
    T = len(h)
    acfg = cfg.get("ac", {})
    do_ac = bool(acfg.get("correct", False))

    # 第 1 步：直流小时裕度
    hr = capacity.Headroom(bg, task["bus"], task["dispatch"], cfg["network"].get("reserve_margin", 0.0))
    U_dc = hr.U(h)
    rigid_dc = capacity.rigid_capacity(U_dc)
    common = dict(
        task_id=task["task_id"], bus=task["bus"], dispatch=task["dispatch"],
        p_rigid_dc_mw=round(rigid_dc["p_rigid"], 3),
        rigid_binding_dc=hr.binding(float(h[rigid_dc["hour"]])),
        rigid_binding_hour=rigid_dc["hour"],
        base_violation=bool(hr.base_violation),
    )

    # 第 2 步：交流修正（可选）
    checker = None
    U = U_dc
    if do_ac:
        checker = ac.AcChecker(cfg, bg, hr)
        corr = checker.ac_headroom(h, U_dc)
        U = corr["U_ac"]
        common.update(
            ac_levels_h=[round(float(x), 3) for x in corr["levels"]],
            ac_levels_dc_mw=[round(float(x), 1) for x in corr["u_dc_levels"]],
            ac_levels_ac_mw=[round(float(x), 1) for x in corr["u_ac_levels"]],
            ac_base_infeasible=corr["base_infeasible"],
        )
    rigid = capacity.rigid_capacity(U)
    common.update(
        p_rigid_mw=round(rigid["p_rigid"], 3),
        ac_derate_pct=round(100 * (1 - rigid["p_rigid"] / rigid_dc["p_rigid"]), 2) if rigid_dc["p_rigid"] > 1e-6 else None,
    )
    if checker is not None:
        chk = checker.spot_check(h, U, np.full(T, rigid["p_rigid"]))
        common.update({f"rigid_{k}": v for k, v in chk.items()})

    # 第 3 步：对每组柔性参数求柔性容量
    same_U = bool(np.allclose(U, U_dc))   # 交流修正没有改动裕度时，直流和交流的柔性结果相同
    solver_dc = _FlexSolver(U_dc)
    solver = solver_dc if same_U else _FlexSolver(U)
    rows = []
    for combo in flex_combos(cfg):
        flex = solver.solve(**combo)
        row = dict(common)
        row.update(combo)
        if do_ac:
            flex_dc = solver_dc.solve(**combo)
            row.update(p_flex_dc_mw=round(flex_dc["p_flex"], 3) + 0.0, gain_dc_pct=_gain(flex_dc["p_flex"], rigid_dc["p_rigid"]))
        row.update(
            p_flex_mw=round(flex["p_flex"], 3) + 0.0,
            gain_pct=_gain(flex["p_flex"], rigid["p_rigid"]),
            hours_deferred=flex["hours_deferred"],
            max_defer_mw=round(flex["max_defer_mw"], 3),
            deferred_share_pct=round(100 * flex["deferred_share"], 4),
            eps_needed_pct=round(100 * solver.unconstrained(combo["phi"], combo["rho"], combo["deadline_h"])["deferred_share"], 4),
            max_backlog_mwh=round(flex["max_backlog_mwh"], 2),
        )
        if checker is not None:
            chk = checker.spot_check(h, U, flex["profile"])
            row.update({f"flex_{k}": v for k, v in chk.items()})
        rows.append(row)

    return dict(
        task=task,
        rows=rows,
        runtime_s=round(time.time() - t0, 2),
        ac_runs=checker.n_runs if checker is not None else 0,
        config=cfg,  # 每个结果都带上所用配置，便于追溯
    )


def save_result(cfg: dict, result: dict) -> Path:
    d = results_dir(cfg) / "tasks"
    d.mkdir(parents=True, exist_ok=True)
    p = d / f"task_{result['task']['task_id']:05d}.json"
    tmp = p.with_suffix(".tmp")
    tmp.write_text(json.dumps(result, ensure_ascii=False, indent=1), encoding="utf-8")
    tmp.replace(p)  # 原子写入，避免作业被中断时留下半个文件
    return p
