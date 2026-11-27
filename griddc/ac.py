"""交流潮流：核对与修正。

直流潮流只看线路上的有功，不看电压和无功，结果偏乐观。这里用 pandapower 的交流潮流做两件事：
1. 修正：在若干个负荷水平上，用二分法找出交流潮流下真正可行的接入功率，得到"交流小时裕度"。
2. 抽查：对最终的用电曲线，在最紧张的若干小时再跑一遍交流潮流确认。
"""
import copy
import warnings

import numpy as np
import pandapower as pp

from .network import load_net

try:  # 有 numba 时 pandapower 快很多
    import numba  # noqa: F401
    _NUMBA = True
except Exception:  # pragma: no cover
    _NUMBA = False


class AcChecker:
    def __init__(self, cfg: dict, bg: dict, headroom):
        self.cfg, self.bg, self.hr = cfg, bg, headroom
        self.v = cfg["ac"]
        ncfg = cfg["network"]
        self.base = load_net(cfg)
        self.load_p0 = self.base.load.p_mw.values * ncfg["load_scale"]
        self.load_q0 = self.base.load.q_mvar.values * ncfg["load_scale"]
        self.rating_scale = ncfg["rating_scale"]
        self.tanphi = float(np.tan(np.arccos(self.v["dc_power_factor"])))
        # 内部母线编号 -> pandapower 母线编号
        self.col_of_bus = dict(zip(bg["pp_bus"].tolist(), bg["col"].tolist()))
        self.dc_load = pp.create_load(self.base, bus=headroom.bus, p_mw=0.0, q_mvar=0.0, name="datacenter")
        # 每台机组占所在母线装机的比例，用来把母线出力分给各机组
        cap_bus = {}
        for tab in ("gen", "sgen", "ext_grid"):
            df = getattr(self.base, tab)
            for b, c in zip(df.bus.values, df.max_p_mw.values):
                cap_bus[b] = cap_bus.get(b, 0.0) + c
        self.unit_frac = {}
        for tab in ("gen", "sgen"):
            df = getattr(self.base, tab)
            self.unit_frac[tab] = np.array([c / cap_bus[b] if cap_bus[b] > 0 else 0.0 for b, c in zip(df.bus.values, df.max_p_mw.values)])
        self.n_runs = 0

    def run(self, h: float, p: float) -> dict:
        """在负荷水平 h、数据中心功率 p 下跑一次交流潮流，返回是否合格及各项指标。"""
        net = self.base
        net.load.loc[net.load.index != self.dc_load, "p_mw"] = self.load_p0 * h
        net.load.loc[net.load.index != self.dc_load, "q_mvar"] = self.load_q0 * h
        net.load.loc[self.dc_load, ["p_mw", "q_mvar"]] = [p, p * self.tanphi]
        g = self.hr.dispatch_at(h, p)  # 各母线出力（内部编号）
        for tab in ("gen", "sgen"):
            df = getattr(net, tab)
            if len(df):
                gb = np.array([g[self.col_of_bus[b]] for b in df.bus.values])
                df["p_mw"] = gb * self.unit_frac[tab]
        self.n_runs += 1
        try:
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")
                pp.runpp(net, numba=_NUMBA, init="flat")
        except Exception:
            return dict(ok=False, converged=False, line=np.inf, trafo=np.inf, vmin=0.0, vmax=np.inf)
        line = float(net.res_line.loading_percent.max()) / self.rating_scale if len(net.res_line) else 0.0
        trafo = float(net.res_trafo.loading_percent.max()) / self.rating_scale if len(net.res_trafo) else 0.0
        vmin, vmax = float(net.res_bus.vm_pu.min()), float(net.res_bus.vm_pu.max())
        ok = max(line, trafo) <= self.v["line_limit_pct"] + 1e-6
        if self.v.get("check_voltage", True):
            ok = ok and vmin >= self.v["vm_min"] - 1e-6 and vmax <= self.v["vm_max"] + 1e-6
        return dict(ok=ok, converged=True, line=line, trafo=trafo, vmin=vmin, vmax=vmax)

    def max_feasible(self, h: float, upper: float) -> float:
        """负荷水平 h 下，交流潮流可行的最大接入功率（不超过直流裕度 upper），二分法。"""
        if upper <= 0:
            return 0.0
        if self.run(h, upper)["ok"]:
            return upper
        if not self.run(h, 0.0)["ok"]:
            return 0.0  # 不接数据中心时就已不合格
        lo, hi = 0.0, upper
        tol = max(self.v["bisect_tol_mw"], 1e-3)
        while hi - lo > tol:
            mid = 0.5 * (lo + hi)
            if self.run(h, mid)["ok"]:
                lo = mid
            else:
                hi = mid
        return lo

    def ac_headroom(self, h_all: np.ndarray, U_dc: np.ndarray) -> dict:
        """把直流小时裕度修正为交流小时裕度。

        做法：在 n_levels 个负荷水平上分别求交流可行的最大功率，其余负荷水平线性插值，
        再乘以安全系数，并且不超过直流裕度。
        """
        levels = np.linspace(h_all.min(), h_all.max(), self.v["n_levels"])
        u_dc_lv = self.hr.U(levels)
        u_ac_lv = np.array([self.max_feasible(float(h), float(u)) for h, u in zip(levels, u_dc_lv)])
        ratio = np.where(u_dc_lv > 1e-6, u_ac_lv / np.maximum(u_dc_lv, 1e-6), 1.0)
        # 对"交流/直流"的比值插值，比直接对功率插值更平滑
        r_all = np.interp(h_all, levels, ratio)
        safety = 1.0 - self.v["safety_margin"]
        U_ac = np.where(r_all < 1.0 - 1e-9, U_dc * r_all * safety, U_dc)
        return dict(U_ac=U_ac, levels=levels, u_dc_levels=u_dc_lv, u_ac_levels=u_ac_lv,
                    base_infeasible=bool(np.any((u_ac_lv <= 0) & (u_dc_lv > 0))))

    def spot_check(self, h_all: np.ndarray, U: np.ndarray, profile: np.ndarray) -> dict:
        """对最终用电曲线，在裕度最紧的若干小时做交流抽查。"""
        hours = np.argsort(U - profile)[: self.v["n_hours"]]
        rs = [self.run(float(h_all[t]), float(profile[t])) for t in hours]
        return dict(
            ac_ok=bool(all(r["ok"] for r in rs)),
            ac_max_line_pct=round(max(r["line"] for r in rs), 2),
            ac_max_trafo_pct=round(max(r["trafo"] for r in rs), 2),
            ac_vm_min=round(min(r["vmin"] for r in rs), 4),
            ac_vm_max=round(max(r["vmax"] for r in rs), 4),
        )
