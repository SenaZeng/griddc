"""交流潮流抽查：直流潮流忽略了无功和网损，结果偏乐观，这里用 pandapower 的交流潮流核对。

只抽查最紧张的若干小时（小时裕度与实际用电之差最小的时刻），不跑全年。
"""
import copy

import numpy as np
import pandapower as pp

from .network import load_net


def ac_check(cfg: dict, bg: dict, bus: int, profile: np.ndarray, hours) -> dict:
    ncfg, vcfg = cfg["network"], cfg["verify"]
    base = load_net(cfg)
    load_p0 = base.load.p_mw.values * ncfg["load_scale"]
    load_q0 = base.load.q_mvar.values * ncfg["load_scale"]
    cap_total = float(bg["gen_cap_total"])
    pf = vcfg["dc_power_factor"]
    tanphi = np.tan(np.arccos(pf))

    worst_line, worst_trafo, vmin, vmax, failed = 0.0, 0.0, 9.0, 0.0, 0
    for t in hours:
        net = copy.deepcopy(base)
        ht = float(bg["h"][t])
        net.load["p_mw"] = load_p0 * ht
        net.load["q_mvar"] = load_q0 * ht
        p_dc = float(profile[t])
        k = (load_p0.sum() * ht + p_dc) / cap_total  # 各机组的出力比例
        for tab in ("gen", "sgen"):
            df = getattr(net, tab)
            if len(df):
                df["p_mw"] = df.max_p_mw.values * k
        pp.create_load(net, bus=bus, p_mw=p_dc, q_mvar=p_dc * tanphi, name="datacenter")
        try:
            pp.runpp(net, numba=False)
        except Exception:
            failed += 1
            continue
        if len(net.res_line):
            worst_line = max(worst_line, float(net.res_line.loading_percent.max()))
        if len(net.res_trafo):
            worst_trafo = max(worst_trafo, float(net.res_trafo.loading_percent.max()))
        vmin = min(vmin, float(net.res_bus.vm_pu.min()))
        vmax = max(vmax, float(net.res_bus.vm_pu.max()))

    ok = (
        failed == 0
        and max(worst_line, worst_trafo) <= vcfg["line_limit_pct"] + 1e-6
        and vmin >= vcfg["vm_min"] - 1e-6
        and vmax <= vcfg["vm_max"] + 1e-6
    )
    return dict(
        ac_ok=bool(ok),
        ac_hours_checked=len(list(hours)),
        ac_not_converged=failed,
        ac_max_line_pct=round(worst_line, 2),
        ac_max_trafo_pct=round(worst_trafo, 2),
        ac_vm_min=round(vmin, 4),
        ac_vm_max=round(vmax, 4),
    )


def tightest_hours(U: np.ndarray, profile: np.ndarray, n: int):
    """返回裕度最紧的 n 个小时。"""
    slack = U - profile
    return [int(i) for i in np.argsort(slack)[:n]]
