"""载入算例，生成全年背景运行状态（与接入母线无关，算一次存下来复用）。

核心简化：
1. 直流潮流：线路潮流 = PTDF × 节点注入功率，是线性的。
2. 背景负荷按同一条年曲线 h(t) 整体缩放。
3. 发电跟随规则有两种（见 capacity.py）：
   proportional：每台机组出力 = 装机容量 × 总负荷 / 总装机；
   redispatch：调度员可以自由安排各电厂出力，只要不越限。
背景状态与发电规则无关的部分（PTDF、限额、负荷曲线）在这里算好并缓存。
"""
import copy
from pathlib import Path

import numpy as np
import pandapower as pp
import pandapower.networks as pn
from pandapower.pypower.idx_brch import F_BUS, RATE_A, T_BUS
from pandapower.pypower.idx_bus import BUS_TYPE, REF
from pandapower.pypower.makePTDF import makePTDF

from .profiles import rts_annual_profile
from .rts_data import lte_factor


def load_net(cfg: dict):
    """按配置载入 pandapower 算例。"""
    return getattr(pn, cfg["network"]["case"])()


def gen_capacity_by_bus(net) -> np.ndarray:
    """各母线（pandapower 编号）的发电装机容量，MW。"""
    cap = np.zeros(len(net.bus))
    for tab in ("gen", "sgen", "ext_grid"):
        df = getattr(net, tab)
        if len(df):
            np.add.at(cap, df.bus.values, df.max_p_mw.values)
    return cap


def build_background(cfg: dict) -> dict:
    ncfg = cfg["network"]
    net = load_net(cfg)
    pp.rundcpp(net)  # 运行一次，让 pandapower 生成内部矩阵

    ppc = net._ppc
    bus = np.real(ppc["bus"])
    branch = np.real(ppc["branch"])
    slack = int(np.where(bus[:, BUS_TYPE] == REF)[0][0])
    ptdf = np.real(makePTDF(ppc["baseMVA"], bus, branch, slack))  # 支路数 × 母线数

    # pandapower 母线编号 -> 内部矩阵的行列号
    lookup = net._pd2ppc_lookups["bus"]
    pp_bus = net.bus.index.values
    col = lookup[pp_bus]

    nb = bus.shape[0]
    load_peak = np.zeros(nb)
    np.add.at(load_peak, lookup[net.load.bus.values], net.load.p_mw.values * ncfg["load_scale"])
    gen_cap = np.zeros(nb)
    gen_cap[col] = gen_capacity_by_bus(net)
    share = gen_cap / gen_cap.sum()  # 每增加 1 MW 负荷，各母线发电增加的份额

    # 峰值时刻的背景潮流
    inj_peak = share * load_peak.sum() - load_peak
    f0_peak = ptdf @ inj_peak

    raw = branch[:, RATE_A] * ncfg["rating_scale"]
    raw[raw <= 0] = np.inf  # 限额为 0 表示原始数据没给限额

    # 无功修正：直流潮流看不到无功，但电缆充电等无功会占用线路容量。
    # 做法：跑一次峰值时刻的交流潮流，取各支路的无功 Q，把有功限额降为 sqrt(F^2 - Q^2)。
    q = np.zeros_like(raw)
    if ncfg.get("q_derate", False):
        q = _peak_reactive_flows(net, ncfg["load_scale"], float(gen_cap.sum()))

    def derate(f):
        out = f.copy()
        fin = np.isfinite(out)
        out[fin] = np.sqrt(np.maximum(out[fin] ** 2 - q[fin] ** 2, 0.0))
        return out

    limits = derate(raw)

    names = [f"line{i}:{net.line.from_bus[i]}-{net.line.to_bus[i]}" for i in net.line.index]
    names += [f"trafo{i}:{net.trafo.hv_bus[i]}-{net.trafo.lv_bus[i]}" for i in net.trafo.index]
    assert len(names) == len(limits), "支路顺序与预期不符，请检查算例是否含其他支路元件"

    names = np.array(names)

    # 约束矩阵：每一行是"某种运行状态下某条支路的潮流"对节点注入的灵敏度。
    # 前面若干行是正常状态（N-0）；启用 N-1 后，再为每一种"单条支路断开"追加一组行。
    cons_M, cons_F, cons_names = [ptdf], [limits], [names]
    skipped = []
    n1 = cfg.get("n1", {})
    if n1.get("enabled", False):
        fb, tb = branch[:, F_BUS].astype(int), branch[:, T_BUS].astype(int)
        # 事故后允许的限额：lte = 各支路采用 RTS 原始数据的长期事故限额；scale = 统一倍数
        if n1.get("rating", "scale") == "lte":
            pairs = [(int(net.line.from_bus[i]), int(net.line.to_bus[i])) for i in net.line.index]
            pairs += [(int(net.trafo.hv_bus[i]), int(net.trafo.lv_bus[i])) for i in net.trafo.index]
            factor = np.array([lte_factor(a, b) for a, b in pairs])
        else:
            factor = np.full(len(raw), float(n1.get("rating_scale", 1.0)))
        limits_n1 = derate(raw * factor)
        for k in range(len(limits)):
            den = 1.0 - (ptdf[k, fb[k]] - ptdf[k, tb[k]])
            if abs(den) < 1e-6:
                skipped.append(str(names[k]))  # 断开后电网解列（唯一联络线），不在 N-1 范围内
                continue
            # 支路 k 断开后，其余支路的潮流灵敏度（线路开断分布因子）
            Pk = ptdf + np.outer((ptdf[:, fb[k]] - ptdf[:, tb[k]]) / den, ptdf[k])
            keep = np.arange(len(limits)) != k
            cons_M.append(Pk[keep])
            cons_F.append(limits_n1[keep])
            cons_names.append(np.array([f"{n}@out({names[k]})" for n in names[keep]]))
    cons_M = np.vstack(cons_M)
    cons_F = np.concatenate(cons_F)
    cons_names = np.concatenate(cons_names)

    return dict(
        h=rts_annual_profile(),
        ptdf=ptdf,
        f0_peak=f0_peak,
        limits=limits,
        cons_M=cons_M,
        cons_F=cons_F,
        cons_names=cons_names,
        n1_skipped=np.array(skipped, dtype=str),
        share=share,
        load_peak=load_peak,
        gen_cap=gen_cap,
        gen_cap_total=np.array(gen_cap.sum()),
        pp_bus=pp_bus,
        col=col,
        branch_names=names,
    )


def _peak_reactive_flows(net, load_scale: float, cap_total: float) -> np.ndarray:
    """峰值时刻、无数据中心时，各支路两端无功的较大值（Mvar）。顺序：线路在前，变压器在后。"""
    n = copy.deepcopy(net)
    n.load["p_mw"] = n.load.p_mw * load_scale
    n.load["q_mvar"] = n.load.q_mvar * load_scale
    k = n.load.p_mw.sum() / cap_total
    for tab in ("gen", "sgen"):
        df = getattr(n, tab)
        if len(df):
            df["p_mw"] = df.max_p_mw.values * k
    pp.runpp(n, numba=False)
    ql = np.maximum(n.res_line.q_from_mvar.abs().values, n.res_line.q_to_mvar.abs().values)
    qt = np.maximum(n.res_trafo.q_hv_mvar.abs().values, n.res_trafo.q_lv_mvar.abs().values)
    return np.concatenate([ql, qt])


def cache_path(cfg: dict) -> Path:
    return Path(cfg["paths"]["cache"]) / f"{cfg['name']}_background.npz"


def save_background(bg: dict, cfg: dict) -> Path:
    p = cache_path(cfg)
    p.parent.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(p, **bg)
    return p


def load_background(cfg: dict) -> dict:
    p = cache_path(cfg)
    if not p.exists():
        raise FileNotFoundError(f"找不到背景状态缓存 {p}，请先运行 scripts/prepare.py")
    with np.load(p, allow_pickle=False) as z:
        return {k: z[k] for k in z.files}
