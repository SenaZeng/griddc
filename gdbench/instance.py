"""题目实例：从 RTS-24 生成带扰动的变体，写成题目文件。

题目文件（全部公开给被测模型）：
  network.json       pandapower 网络
  generators.csv     全部机组：编号、母线、最大出力
  limits.csv         全部支路：编号、起止母线、正常限额、事故后限额（MW）
  load_profile.csv   每小时的负荷水平系数 h
"""
import csv
import hashlib
import json
from pathlib import Path

import numpy as np
import pandapower as pp
import pandapower.networks as pn

from griddc.profiles import rts_annual_profile
from griddc.rts_data import RATINGS

PEAK_WEEK = 50  # 第 51 周（从 0 计数为 50），全年负荷最高的一周


def horizon_profile(kind: str) -> np.ndarray:
    """S：单时刻（年峰值）；D：峰值日 24 小时；W：峰值周 168 小时；Y：全年 8736 小时。"""
    h = rts_annual_profile()
    w0 = PEAK_WEEK * 168
    if kind == "S":
        return np.array([1.0])
    if kind == "D":
        return h[w0 + 24 : w0 + 48]  # 峰值周的周二
    if kind == "W":
        return h[w0 : w0 + 168]
    if kind == "Y":
        return h
    raise ValueError(kind)


def branch_table(net):
    """(支路编号, 起始母线, 终止母线)，线路在前、变压器在后，与 pandapower 内部顺序一致。"""
    rows = [(f"line_{i}", int(net.line.from_bus[i]), int(net.line.to_bus[i])) for i in net.line.index]
    rows += [(f"trafo_{i}", int(net.trafo.hv_bus[i]), int(net.trafo.lv_bus[i])) for i in net.trafo.index]
    return rows


def generator_table(net):
    rows = []
    for tab in ("gen", "sgen", "ext_grid"):
        df = getattr(net, tab)
        for i in df.index:
            rows.append((f"{tab}_{i}", int(df.bus[i]), float(df.max_p_mw[i])))
    return rows


def make_variant(seed: int, load_scale: float, rating_scale: float, jitter: float):
    """生成一个电网变体。双回线（同起止母线）共用同一个限额扰动系数。"""
    rng = np.random.default_rng(seed)
    net = pn.case24_ieee_rts()
    net.load["p_mw"] = net.load.p_mw * load_scale
    net.load["q_mvar"] = net.load.q_mvar * load_scale
    factor = {}
    limits = []
    for bid, f, t in branch_table(net):
        key = frozenset((f, t))
        if key not in factor:
            factor[key] = 1.0 + jitter * (2 * rng.random() - 1)
        r = RATINGS.get((f, t)) or RATINGS[(t, f)]
        k = rating_scale * factor[key]
        limits.append((bid, f, t, round(r[0] * k, 3), round(r[1] * k, 3)))
    return net, limits


def write_instance(path, net, limits, h, task: dict):
    path = Path(path)
    path.mkdir(parents=True, exist_ok=True)
    pp.to_json(net, str(path / "network.json"))
    with open(path / "generators.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["gen_id", "bus", "p_max_mw"])
        w.writerows(generator_table(net))
    with open(path / "limits.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["branch_id", "from_bus", "to_bus", "normal_mw", "emergency_mw"])
        w.writerows(limits)
    with open(path / "load_profile.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["hour", "h"])
        w.writerows((i + 1, repr(float(x))) for i, x in enumerate(h))
    (path / "task.json").write_text(json.dumps(task, ensure_ascii=False, indent=1), encoding="utf-8")


def file_hashes(path) -> dict:
    out = {}
    for name in ("network.json", "generators.csv", "limits.csv", "load_profile.csv", "task.json"):
        out[name] = hashlib.sha256((Path(path) / name).read_bytes()).hexdigest()[:16]
    return out
