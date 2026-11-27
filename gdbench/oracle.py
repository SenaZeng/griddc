"""标准答案生成器（oracle）。

方法：PTDF 加线路开断分布因子，把所有网络约束写成 |M × 节点注入| <= F；
每小时的约束合并成小时裕度 U(t)；柔性问题是关于 (P, d, r) 的线性规划。
小时裕度的计算复用阶段 0 已测试过的 griddc.capacity.Headroom。
"""
import csv
import json
from pathlib import Path

import numpy as np
import pandapower as pp
from pandapower.pypower.idx_brch import F_BUS, T_BUS
from pandapower.pypower.idx_bus import BUS_TYPE, REF
from pandapower.pypower.makePTDF import makePTDF
from scipy import sparse
from scipy.optimize import linprog

from griddc import capacity

TIGHT = 0.999  # 紧约束口径：潮流达到限额的 99.9% 及以上
ADEQ = "generation_adequacy"


class Model:
    """从题目文件读入的电网模型。"""

    def __init__(self, path, limit_override=None):
        path = Path(path)
        self.path = path
        self.net = pp.from_json(str(path / "network.json"))
        self.task = json.loads((path / "task.json").read_text(encoding="utf-8"))
        with open(path / "load_profile.csv") as f:
            self.h = np.array([float(r["h"]) for r in csv.DictReader(f)])
        with open(path / "limits.csv") as f:
            lim = {r["branch_id"]: (float(r["normal_mw"]), float(r["emergency_mw"])) for r in csv.DictReader(f)}
        if limit_override:
            lim.update(limit_override)
        with open(path / "generators.csv") as f:
            gens = [(r["gen_id"], int(r["bus"]), float(r["p_max_mw"])) for r in csv.DictReader(f)]

        net = self.net
        pp.rundcpp(net)
        ppc = net._ppc
        bus, branch = np.real(ppc["bus"]), np.real(ppc["branch"])
        slack = int(np.where(bus[:, BUS_TYPE] == REF)[0][0])
        self.ptdf = np.real(makePTDF(ppc["baseMVA"], bus, branch, slack))
        self.slack_col = slack
        lookup = net._pd2ppc_lookups["bus"]
        self.pp_bus = net.bus.index.values
        self.col = lookup[self.pp_bus]
        self.col_of = dict(zip(self.pp_bus.tolist(), self.col.tolist()))
        self.bids = [f"line_{i}" for i in net.line.index] + [f"trafo_{i}" for i in net.trafo.index]
        assert len(self.bids) == self.ptdf.shape[0]
        self.normal = np.array([lim[b][0] for b in self.bids])
        self.emerg = np.array([lim[b][1] for b in self.bids])
        self.fb, self.tb = branch[:, F_BUS].astype(int), branch[:, T_BUS].astype(int)

        nb = self.ptdf.shape[1]
        self.gens = gens
        self.gen_cap = np.zeros(nb)
        for _, b, pmax in gens:
            self.gen_cap[self.col_of[b]] += pmax
        self.load_peak = np.zeros(nb)
        np.add.at(self.load_peak, lookup[net.load.bus.values], net.load.p_mw.values)
        # 文件里各机组的原始出力（只用于构造"沿用默认出力"这种错法的指纹）
        self.gen_file = np.zeros(nb)
        for tab in ("gen", "sgen"):
            df = getattr(net, tab)
            np.add.at(self.gen_file, lookup[df.bus.values], df.p_mw.values)

        den = 1.0 - (self.ptdf[np.arange(len(self.bids)), self.fb] - self.ptdf[np.arange(len(self.bids)), self.tb])
        self.bridge = np.abs(den) < 1e-6  # 断开后电网解列的支路
        self._den = den

    # ---------- 约束矩阵 ----------
    def constraints(self, n1: bool, n1_limits: str = "emergency"):
        """返回 (M, F, names)。names 的元素是 (支路, 断开的支路或 None)。"""
        M, F = [self.ptdf], [self.normal]
        names = [(b, None) for b in self.bids]
        if n1:
            lim = self.emerg if n1_limits == "emergency" else self.normal
            idx = np.arange(len(self.bids))
            for k in idx:
                if self.bridge[k]:
                    continue
                Pk = self.ptdf + np.outer((self.ptdf[:, self.fb[k]] - self.ptdf[:, self.tb[k]]) / self._den[k], self.ptdf[k])
                keep = idx != k
                M.append(Pk[keep])
                F.append(lim[keep])
                names += [(self.bids[i], self.bids[k]) for i in idx[keep]]
        return np.vstack(M), np.concatenate(F), names

    def bg(self, n1: bool, n1_limits: str = "emergency", gen_cap=None, rows=None):
        """组装成 griddc.capacity.Headroom 需要的输入。rows 可只取部分约束行。"""
        M, F, names = self.constraints(n1, n1_limits)
        if rows is not None:
            M, F, names = M[rows], F[rows], [names[i] for i in rows]
        gc = self.gen_cap if gen_cap is None else gen_cap
        return dict(cons_M=M, cons_F=F, cons_names=np.array([f"{a}|{b}" for a, b in names], dtype=object),
                    share=gc / gc.sum(), load_peak=self.load_peak, gen_cap=gc, gen_cap_total=np.array(gc.sum()),
                    pp_bus=self.pp_bus, col=self.col), names

    def headroom(self, bus: int, rule: str, n1: bool, **kw):
        bg, names = self.bg(n1, **kw)
        hr = capacity.Headroom(bg, bus, {"A": "proportional", "B": "redispatch"}[rule])
        hr.cons = [names[i] for i in np.where(np.isfinite(bg["cons_F"]))[0]]
        return hr

    def unit_dispatch(self, g_bus: np.ndarray) -> dict:
        """把各母线的出力按最大出力比例分给母线上的各机组。"""
        out = {}
        for gid, b, pmax in self.gens:
            c = self.col_of[b]
            out[gid] = float(g_bus[c] * pmax / self.gen_cap[c]) if self.gen_cap[c] > 0 else 0.0
        return out


# ---------- 刚性容量 ----------
def rigid(model: Model, bus: int, rule: str, n1: bool, **kw) -> dict:
    hr = model.headroom(bus, rule, n1, **kw)
    U = hr.U(model.h)
    t = int(np.argmin(U))
    return dict(value=float(U[t]), hour=t + 1, U=U, hr=hr, base_violation=bool(hr.base_violation))


def tight_set(model: Model, bus: int, n1: bool, P: float, threshold: float = TIGHT):
    """规则 A 下，数据中心功率恒为 P 时，全部时段里达到限额 threshold 及以上的约束。

    返回 (紧约束集合, 紧约束之外的最大负载率)。集合元素是 (支路, 断开支路或 None)，或发电充裕性。
    """
    hr = model.headroom(bus, "A", n1)
    h = model.h
    load = np.abs(np.outer(h, hr.f0p) + np.outer(np.full(len(h), P), hr.sens)) / hr.F  # 小时 × 约束行
    row_max = load.max(axis=0)
    tight = {hr.cons[i] for i in np.where(row_max >= threshold)[0]}
    adq = float(((h * hr.load_tot + P) / hr.cap_avail).max())
    if adq >= threshold:
        tight.add(ADEQ)
    rest = [row_max[i] for i in range(len(row_max)) if row_max[i] < threshold]
    if adq < threshold:
        rest.append(adq)
    return tight, (max(rest) if rest else 0.0)


# ---------- 柔性：精确时限（先推迟先补回）的线性规划 ----------
def flex_lp(U, phi, rho, D, eps=None, mode="max_P", P=None, method="highs", main_only=False, P_min=None, phi_max=None):
    """柔性模型。记 d[t] 为推迟功率，r[t] 为补算功率，C、R 为各自的累计量。

      实际用电     P - d[t] + r[t] <= U[t]
      推迟上限     0 <= d[t] <= phi * P
      补算上限     0 <= r[t] <= rho * P
      不提前补算   R[t] <= C[t]
      时限         C[t-D] <= R[t]（t <= D 时 C[t-D] 取 0）
      期末无积压   R[T] = C[T]
      预算（可选） sum(d) <= eps * P * T

    mode：max_P 求最大容量；min_defer 在给定 P 下求最小推迟电量；min_phi 在给定 P 下求最小 phi。

    求最大容量和最小 phi 都分两阶段，目标函数里不掺任何附加项：
      第一阶段 main_only=True，只优化主目标；
      第二阶段用 P_min 或 phi_max 把主目标固定在最优值上，再最小化推迟电量，得到一份干净的参考计划。
    返回的 status 是求解器的原始状态码：0 成功，2 明确不可行，其他为求解失败（不能当作不可行）。
    """
    U = np.maximum(np.asarray(U, dtype=float), 0.0)
    T = len(U)
    D = int(D)
    i0, idd, ir, iC, iR = 0, 1, 1 + T, 1 + 2 * T, 1 + 3 * T
    n = 1 + 4 * T
    ar = np.arange(T)
    one = np.ones(T)
    rows_ub, b_ub, rows_eq, b_eq = [], [], [], []

    def mat(triples, nrow):
        r = np.concatenate([np.asarray(a[0]) for a in triples])
        c = np.concatenate([np.asarray(a[1]) for a in triples])
        v = np.concatenate([np.asarray(a[2], dtype=float) for a in triples])
        return sparse.csr_matrix((v, (r, c)), shape=(nrow, n))

    z = np.zeros(T, dtype=int)
    if mode == "max_P":
        rows_ub.append(mat([(ar, z + i0, one), (ar, idd + ar, -one), (ar, ir + ar, one)], T)); b_ub.append(U)
        rows_ub.append(mat([(ar, idd + ar, one), (ar, z + i0, -phi * one)], T)); b_ub.append(np.zeros(T))
        rows_ub.append(mat([(ar, ir + ar, one), (ar, z + i0, -rho * one)], T)); b_ub.append(np.zeros(T))
        if eps is not None:
            rows_ub.append(mat([(z, idd + ar, one), ([0], [i0], [-eps * T])], 1)); b_ub.append(np.zeros(1))
    else:
        rows_ub.append(mat([(ar, idd + ar, -one), (ar, ir + ar, one)], T)); b_ub.append(U - P)
        if mode == "min_defer":
            rows_ub.append(mat([(ar, idd + ar, one)], T)); b_ub.append(np.full(T, phi * P))
        else:  # min_phi：第 0 个变量是 phi
            rows_ub.append(mat([(ar, idd + ar, one), (ar, z + i0, -P * one)], T)); b_ub.append(np.zeros(T))
        rows_ub.append(mat([(ar, ir + ar, one)], T)); b_ub.append(np.full(T, rho * P))
        if eps is not None:
            rows_ub.append(mat([(z, idd + ar, one)], 1)); b_ub.append(np.array([eps * P * T]))
    # 累计量的递推：C[t] = C[t-1] + d[t]，R[t] = R[t-1] + r[t]
    rows_eq.append(mat([(ar, iC + ar, one), (ar[1:], iC + ar[:-1], -one[1:]), (ar, idd + ar, -one)], T)); b_eq.append(np.zeros(T))
    rows_eq.append(mat([(ar, iR + ar, one), (ar[1:], iR + ar[:-1], -one[1:]), (ar, ir + ar, -one)], T)); b_eq.append(np.zeros(T))
    rows_eq.append(mat([([0], [iR + T - 1], [1.0]), ([0], [iC + T - 1], [-1.0])], 1)); b_eq.append(np.zeros(1))
    rows_ub.append(mat([(ar, iR + ar, one), (ar, iC + ar, -one)], T)); b_ub.append(np.zeros(T))  # R <= C
    if D < T:
        k = np.arange(T - D)
        rows_ub.append(mat([(k, iC + k, np.ones(len(k))), (k, iR + k + D, -np.ones(len(k)))], T - D)); b_ub.append(np.zeros(T - D))

    cost = np.zeros(n)
    bounds = [(0, None)] * n
    if mode == "max_P":
        if main_only:
            cost[i0] = -1.0
        else:
            cost[idd : idd + T] = 1.0
            bounds[i0] = (P_min, None)
    elif mode == "min_defer":
        cost[idd : idd + T] = 1.0
        bounds[i0] = (0, 0)
    else:
        if main_only:
            cost[i0] = 1.0
            bounds[i0] = (0, 1)
        else:
            cost[idd : idd + T] = 1.0
            bounds[i0] = (0, phi_max)
    res = linprog(cost, A_ub=sparse.vstack(rows_ub, format="csr"), b_ub=np.concatenate(b_ub),
                  A_eq=sparse.vstack(rows_eq, format="csr"), b_eq=np.concatenate(b_eq), bounds=bounds, method=method)
    if res.status != 0:
        return dict(status=res.status, message=res.message)
    x = res.x
    d, r = x[idd : idd + T], x[ir : ir + T]
    d, r = np.where(d < 1e-9, 0.0, d), np.where(r < 1e-9, 0.0, r)
    out = dict(status=0, d=d, r=r, deferred_mwh=float(d.sum()))
    if mode == "max_P":
        out["P"] = float(x[i0])
    elif mode == "min_phi":
        out["phi"] = float(x[i0])
    return out


def _solve(U, *args, **kw):
    """先用单纯形法，失败（非明确不可行）时换内点法重试。"""
    sol = flex_lp(U, *args, **kw)
    if sol["status"] not in (0, 2):
        sol = flex_lp(U, *args, method="highs-ipm", **kw)
    return sol


def max_flexible(U, phi, rho, D, eps=None) -> dict:
    """两阶段求最大柔性容量。返回 P（第一阶段的最优值）和一份推迟电量最小的参考计划。"""
    s1 = _solve(U, phi, rho, D, eps, mode="max_P", main_only=True)
    if s1["status"] != 0:
        return s1
    P = s1["P"]
    s2 = _solve(U, phi, rho, D, eps, mode="max_P", P_min=P * (1 - 1e-9))
    if s2["status"] != 0:  # 第二阶段只是为了让计划更干净，失败时退回第一阶段的计划
        return dict(status=0, P=P, d=s1["d"], r=s1["r"], deferred_mwh=s1["deferred_mwh"], stage2=False)
    return dict(status=0, P=P, d=s2["d"], r=s2["r"], deferred_mwh=s2["deferred_mwh"], stage2=True)


def min_phi(U, P, rho, D) -> dict:
    """两阶段求给定 P 下的最小可推迟比例。"""
    s1 = _solve(U, None, rho, D, None, mode="min_phi", P=P, main_only=True)
    if s1["status"] != 0:
        return s1
    phi = s1["phi"]
    s2 = _solve(U, None, rho, D, None, mode="min_phi", P=P, phi_max=phi * (1 + 1e-9) + 1e-12)
    if s2["status"] != 0:
        return dict(status=0, phi=phi, d=s1["d"], r=s1["r"], deferred_mwh=s1["deferred_mwh"], stage2=False)
    return dict(status=0, phi=phi, d=s2["d"], r=s2["r"], deferred_mwh=s2["deferred_mwh"], stage2=True)


def flexible(model: Model, bus, rule, n1, phi, rho, D, eps=None, **kw) -> dict:
    rg = rigid(model, bus, rule, n1, **kw)
    sol = max_flexible(rg["U"], phi, rho, D, eps)
    if sol["status"] != 0:
        raise RuntimeError(f"柔性容量求解失败，状态码 {sol['status']}")
    return dict(value=sol["P"], d=sol["d"], r=sol["r"], U=rg["U"], rigid=rg["value"], hr=rg["hr"])
