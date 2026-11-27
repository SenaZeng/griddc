"""独立校验器（verifier）。

原则：不使用 oracle 的任何计算逻辑（不用 PTDF 公式、不用开断分布因子、不做优化）。
- 潮流全部来自 pandapower.rundcpp：对每一种运行状态（正常，或某条支路停运），
  在每条母线上放 1 MW 负荷跑一次直流潮流，得到该状态下的"单位响应"；
  直流潮流是线性的，任意注入下的潮流由单位响应叠加得到。
- 解列判断用图的连通性，不用开断分布因子的分母。
- 只做"检查"，即给定方案判断是否合规。
"""
import copy
import csv
import json
import warnings
from pathlib import Path

import networkx as nx
import numpy as np
import pandapower as pp


def as_series(x, T: int, name: str):
    """把提交的序列转成长度为 T 的一维有限实数数组。返回 (数组, None) 或 (None, 错误说明)。"""
    if x is None:
        return None, f"{name} 缺失"
    if isinstance(x, (str, bytes, dict)) or isinstance(x, bool):
        return None, f"{name} 不是数值序列"
    try:
        a = np.asarray(x)
        if a.dtype == object or a.dtype == bool:
            return None, f"{name} 含有非数值元素"
        a = a.astype(float)
    except (TypeError, ValueError):
        return None, f"{name} 含有非数值元素"
    if a.ndim == 0 and T == 1:
        a = a.reshape(1)
    if a.ndim != 1:
        return None, f"{name} 应为一维序列"
    if len(a) != T:
        return None, f"{name} 长度应为 {T}，实际为 {len(a)}"
    if not np.all(np.isfinite(a)):
        return None, f"{name} 含有 NaN 或无穷大"
    return a, None


def as_number(x, name: str):
    if isinstance(x, bool) or not isinstance(x, (int, float, np.integer, np.floating)):
        return None, f"{name} 不是数值"
    if not np.isfinite(x):
        return None, f"{name} 是 NaN 或无穷大"
    return float(x), None


class Verifier:
    def __init__(self, path):
        path = Path(path)
        self.net = pp.from_json(str(path / "network.json"))
        net = self.net
        with open(path / "load_profile.csv") as f:
            self.h = np.array([float(r["h"]) for r in csv.DictReader(f)])
        with open(path / "limits.csv") as f:
            rows = list(csv.DictReader(f))
        self.normal = {r["branch_id"]: float(r["normal_mw"]) for r in rows}
        self.emerg = {r["branch_id"]: float(r["emergency_mw"]) for r in rows}
        with open(path / "generators.csv") as f:
            self.gens = {r["gen_id"]: (int(r["bus"]), float(r["p_max_mw"])) for r in csv.DictReader(f)}
        self.buses = [int(b) for b in net.bus.index]
        self.bpos = {b: i for i, b in enumerate(self.buses)}
        self.branches = [f"line_{i}" for i in net.line.index] + [f"trafo_{i}" for i in net.trafo.index]
        self.ends = {f"line_{i}": (int(net.line.from_bus[i]), int(net.line.to_bus[i])) for i in net.line.index}
        self.ends.update({f"trafo_{i}": (int(net.trafo.hv_bus[i]), int(net.trafo.lv_bus[i])) for i in net.trafo.index})
        self.peak = np.zeros(len(self.buses))
        for b, p in zip(net.load.bus.values, net.load.p_mw.values):
            self.peak[self.bpos[int(b)]] += p
        self.pmax_bus = np.zeros(len(self.buses))
        for b, pmax in self.gens.values():
            self.pmax_bus[self.bpos[b]] += pmax
        self.pmax_total = float(self.pmax_bus.sum())
        self._resp = {}
        self._outages = None

    # ---------- 运行状态 ----------
    def islands(self, bid: str) -> bool:
        """支路 bid 停运后电网是否解列。"""
        g = nx.MultiGraph()
        g.add_nodes_from(self.buses)
        for b, (u, v) in self.ends.items():
            if b != bid:
                g.add_edge(u, v)
        return not nx.is_connected(g)

    def outages(self):
        if self._outages is None:
            self._outages = [b for b in self.branches if not self.islands(b)]
        return self._outages

    def response(self, outage=None) -> np.ndarray:
        """单位响应矩阵：第 j 列是"母线 j 接 1 MW 负荷、由平衡节点供电"时各支路的潮流。"""
        if outage in self._resp:
            return self._resp[outage]
        net = copy.deepcopy(self.net)
        net.load["p_mw"] = 0.0
        net.load["q_mvar"] = 0.0
        for tab in ("gen", "sgen"):
            getattr(net, tab)["p_mw"] = 0.0
        if outage is not None:
            tab, idx = outage.rsplit("_", 1)
            getattr(net, tab).loc[int(idx), "in_service"] = False
        probe = pp.create_load(net, bus=self.buses[0], p_mw=1.0, q_mvar=0.0)
        A = np.zeros((len(self.branches), len(self.buses)))
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            for j, b in enumerate(self.buses):
                net.load.at[probe, "bus"] = b
                pp.rundcpp(net)
                A[:, j] = np.nan_to_num(np.concatenate([net.res_line.p_from_mw.values, net.res_trafo.p_hv_mw.values]))
        self._resp[outage] = A
        return A

    # ---------- 运行点检查 ----------
    def check_operation(self, bus: int, p_dc, rule: str, n1: bool, dispatch=None, tol_mw: float = 1e-4) -> dict:
        """检查数据中心逐小时功率 p_dc 是否合规。

        规则 A：各机组出力按最大出力比例分担，由校验器自己算。
        规则 B：必须提交 dispatch = {机组编号: 逐小时出力}，校验器检查它是否合规。
        """
        T = len(self.h)
        p_dc, err = as_series(p_dc, T, "数据中心功率")
        if err:
            return dict(feasible=False, reason=err, violations=[dict(type="bad_input", detail=err)], max_overload_mw=float("nan"))
        if p_dc.min() < -tol_mw:
            return dict(feasible=False, reason="数据中心功率为负", violations=[dict(type="negative_load")], max_overload_mw=float("nan"))
        load = np.outer(self.h, self.peak)                 # 小时 × 母线
        load[:, self.bpos[bus]] += p_dc
        total = load.sum(axis=1)
        viol = []
        if rule == "A":
            ratio = total / self.pmax_total
            if ratio.max() > 1 + 1e-9:
                t = int(ratio.argmax())
                viol.append(dict(type="generation", hour=t + 1, excess_mw=float(total[t] - self.pmax_total)))
            gen = np.outer(ratio, self.pmax_bus)
        else:
            if not isinstance(dispatch, dict):
                return dict(feasible=False, reason="规则 B 需要提交各机组出力", violations=[dict(type="bad_input", detail="缺少机组出力")], max_overload_mw=float("nan"))
            unknown = sorted(set(dispatch) - set(self.gens))
            if unknown:
                return dict(feasible=False, reason=f"未知的机组编号 {unknown[:3]}", violations=[dict(type="bad_input", detail="未知机组")], max_overload_mw=float("nan"))
            gen = np.zeros_like(load)
            for gid, (b, pmax) in self.gens.items():
                g, err = as_series(dispatch.get(gid), T, f"机组 {gid} 的出力")
                if err:
                    return dict(feasible=False, reason=err, violations=[dict(type="bad_input", detail=err)], max_overload_mw=float("nan"))
                if g.min() < -tol_mw or g.max() > pmax + tol_mw:
                    viol.append(dict(type="gen_bound", gen=gid))
                gen[:, self.bpos[b]] += g
            imb = np.abs(gen.sum(axis=1) - total)
            if imb.max() > tol_mw:
                viol.append(dict(type="balance", hour=int(imb.argmax()) + 1, mismatch_mw=float(imb.max())))
        withdraw = load - gen
        worst = 0.0
        states = [None] + (self.outages() if n1 else [])
        for s in states:
            flows = np.abs(withdraw @ self.response(s).T)  # 小时 × 支路
            lim = np.array([(self.normal if s is None else self.emerg)[b] for b in self.branches])
            if s is not None:
                lim[self.branches.index(s)] = np.inf
            over = flows - lim
            m = float(over.max())
            if m > tol_mw:
                t, k = np.unravel_index(int(over.argmax()), over.shape)
                viol.append(dict(type="branch", hour=int(t) + 1, branch=self.branches[k], outage=s, overload_mw=m))
            worst = max(worst, m)
        return dict(feasible=not viol, violations=viol, max_overload_mw=worst)

    def loading(self, bus: int, p_dc, n1: bool) -> dict:
        """规则 A 下各约束的最大负载率：{(支路, 停运支路或 None): 负载率}，另含发电充裕性。"""
        p_dc = np.atleast_1d(np.asarray(p_dc, dtype=float))
        load = np.outer(self.h, self.peak)
        load[:, self.bpos[bus]] += p_dc
        ratio = load.sum(axis=1) / self.pmax_total
        withdraw = load - np.outer(ratio, self.pmax_bus)
        out = {"generation_adequacy": float(ratio.max())}
        for s in [None] + (self.outages() if n1 else []):
            flows = np.abs(withdraw @ self.response(s).T).max(axis=0)
            for k, b in enumerate(self.branches):
                if b != s:
                    out[(b, s)] = float(flows[k] / (self.normal if s is None else self.emerg)[b])
        return out

    # ---------- 柔性计划检查 ----------
    @staticmethod
    def check_schedule(P, d, r, phi, rho, D, eps=None, tol: float = 1e-4) -> list:
        """检查推迟与补算计划是否符合题面的柔性条款，返回违规清单（空表示合规）。"""
        P, err = as_number(P, "P")
        if err:
            return [err]
        try:
            T = len(d)
        except TypeError:
            return ["d 不是数值序列"]
        d, e1 = as_series(d, T, "d")
        r, e2 = as_series(r, T, "r")
        if e1 or e2:
            return [x for x in (e1, e2) if x]
        if T == 0:
            return ["d 为空"]
        v = []
        if d.min() < -tol or r.min() < -tol:
            v.append("出现负值")
        if d.max() > phi * P + tol:
            v.append("推迟功率超过 phi*P")
        if r.max() > rho * P + tol:
            v.append("补算功率超过 rho*P")
        C, R = np.cumsum(d), np.cumsum(r)
        if np.any(R > C + tol):
            v.append("提前补算（R > C）")
        D = int(D)
        if D < T and np.any(C[: T - D] > R[D:] + tol):
            v.append("补算超过时限")
        if abs(R[-1] - C[-1]) > tol:
            v.append("期末仍有积压")
        if eps is not None and d.sum() > eps * P * T + tol:
            v.append("超过推迟预算")
        return v

    def check_plan(self, bus, P, d, r, n1, phi, rho, D, eps=None, tol_mw: float = 0.1) -> dict:
        """规则 A 下，检查"额定 P 加推迟补算计划"是否同时满足柔性条款和电网约束。"""
        T = len(self.h)
        dd, e1 = as_series(d, T, "d")
        rr, e2 = as_series(r, T, "r")
        Pn, e3 = as_number(P, "P")
        bad = [x for x in (e1, e2, e3) if x]
        if bad:  # 输入不合法：不进入物理校验
            return dict(feasible=False, bad_input=True, schedule_violations=bad, network_violations=[], deferred_mwh=float("nan"))
        sv = self.check_schedule(Pn, dd, rr, phi, rho, D, eps)
        op = self.check_operation(bus, Pn - dd + rr, "A", n1, tol_mw=tol_mw)
        return dict(feasible=(not sv) and op["feasible"], bad_input=False, schedule_violations=sv,
                    network_violations=op.get("violations", []), deferred_mwh=float(dd.sum()))

    def feasible_hours(self, bus: int, p_dc, n1: bool, tol_mw: float = 1e-7) -> np.ndarray:
        """规则 A 下逐小时判断是否合规，返回布尔数组（各小时互不影响）。"""
        p_dc = np.asarray(p_dc, dtype=float)
        load = np.outer(self.h, self.peak)
        load[:, self.bpos[bus]] += p_dc
        ratio = load.sum(axis=1) / self.pmax_total
        ok = ratio <= 1 + 1e-12
        withdraw = load - np.outer(ratio, self.pmax_bus)
        for s in [None] + (self.outages() if n1 else []):
            flows = np.abs(withdraw @ self.response(s).T)
            lim = np.array([(self.normal if s is None else self.emerg)[b] for b in self.branches])
            if s is not None:
                lim[self.branches.index(s)] = np.inf
            ok &= (flows <= lim + tol_mw).all(axis=1)
        return ok

    def hourly_max_by_bisection(self, bus: int, n1: bool, hi: float = 5000.0, iters: int = 60) -> np.ndarray:
        """规则 A 下每小时各自的最大可接入功率：只用逐小时检查，二分得到。"""
        T = len(self.h)
        lo, up = np.zeros(T), np.full(T, hi)
        base_ok = self.feasible_hours(bus, lo, n1)
        for _ in range(iters):
            mid = 0.5 * (lo + up)
            ok = self.feasible_hours(bus, mid, n1)
            lo, up = np.where(ok, mid, lo), np.where(ok, up, mid)
        return np.where(base_ok, lo, 0.0)

    # ---------- 仅用"检查"得到的容量（用来独立核对 oracle） ----------
    def max_rigid_by_bisection(self, bus: int, n1: bool, hi: float = 5000.0, iters: int = 60) -> float:
        """规则 A 下恒定功率的最大可接入容量：只调用 check_operation，二分得到。"""
        T = len(self.h)
        if not self.check_operation(bus, np.zeros(T), "A", n1)["feasible"]:
            return 0.0
        lo = 0.0
        for _ in range(iters):
            mid = 0.5 * (lo + hi)
            if self.check_operation(bus, np.full(T, mid), "A", n1, tol_mw=1e-7)["feasible"]:
                lo = mid
            else:
                hi = mid
        return lo
