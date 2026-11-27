"""把配置里的参数网格展开成任务列表，并执行单个任务。

最小计算单元 = 一个母线 + 一组参数。集群上每个任务是作业阵列里的一个元素。
"""
import itertools
import json
import time
from pathlib import Path

import numpy as np
import yaml

from . import capacity, network, verify


def load_config(path) -> dict:
    with open(path, encoding="utf-8") as f:
        return yaml.safe_load(f)


def expand_tasks(cfg: dict) -> list:
    g = cfg["grid"]
    buses = g["buses"]
    if buses == "all":
        buses = [int(b) for b in network.load_net(cfg).bus.index]
    combos = itertools.product(buses, g["eps"], g["phi"], g["rho"], g["deadline_h"])
    return [
        dict(task_id=i, bus=int(b), eps=float(e), phi=float(p), rho=float(r), deadline_h=float(d))
        for i, (b, e, p, r, d) in enumerate(combos)
    ]


def results_dir(cfg: dict) -> Path:
    return Path(cfg["paths"]["results"]) / cfg["name"]


def run_task(cfg: dict, task: dict, bg: dict = None) -> dict:
    t0 = time.time()
    bg = bg if bg is not None else network.load_background(cfg)
    hr = capacity.hourly_headroom(bg, task["bus"], cfg["network"].get("reserve_margin", 0.0))
    rigid = capacity.rigid_capacity(hr, bg)
    flex = capacity.flexible_capacity(hr["U"], task["eps"], task["phi"], task["rho"], task["deadline_h"])

    out = dict(task)
    out.update(
        p_rigid_mw=round(rigid["p_rigid"], 3),
        rigid_binding=rigid["binding"],
        rigid_binding_hour=rigid["hour"],
        p_flex_mw=round(flex["p_flex"], 3),
        gain_pct=round(100 * (flex["p_flex"] / rigid["p_rigid"] - 1), 2) if rigid["p_rigid"] > 1e-6 else None,
        hours_deferred=flex["hours_deferred"],
        max_defer_mw=round(flex["max_defer_mw"], 3),
        deferred_share_pct=round(100 * flex["deferred_share"], 4),
        max_backlog_mwh=round(flex["max_backlog_mwh"], 2),
        hours_network_binding=int(np.sum(hr["by_network"])),
    )

    v = cfg.get("verify", {})
    if v.get("enabled", False):
        T = len(hr["U"])
        hrs = verify.tightest_hours(hr["U"], np.full(T, rigid["p_rigid"]), v["n_hours"])
        out.update({f"rigid_{k}": val for k, val in verify.ac_check(cfg, bg, task["bus"], np.full(T, rigid["p_rigid"]), hrs).items()})
        hrs = verify.tightest_hours(hr["U"], flex["profile"], v["n_hours"])
        out.update({f"flex_{k}": val for k, val in verify.ac_check(cfg, bg, task["bus"], flex["profile"], hrs).items()})

    out["runtime_s"] = round(time.time() - t0, 2)
    out["config"] = cfg  # 每个结果都带上所用配置，便于追溯
    return out


def save_result(cfg: dict, result: dict) -> Path:
    d = results_dir(cfg) / "tasks"
    d.mkdir(parents=True, exist_ok=True)
    p = d / f"task_{result['task_id']:05d}.json"
    tmp = p.with_suffix(".tmp")
    tmp.write_text(json.dumps(result, ensure_ascii=False, indent=1), encoding="utf-8")
    tmp.replace(p)  # 原子写入，避免作业被中断时留下半个文件
    return p
