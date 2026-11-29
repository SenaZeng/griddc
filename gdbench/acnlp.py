"""参考解的第二种方法：自写潮流 + 解析导数的非线性规划。

与 acopt.py 的逐次线性规划互相核对。两者的差别：
- acopt.py 调用 pandapower 的完整潮流，用有限差分求灵敏度，逐次解线性规划；
- 本模块只用 pandapower 取一次网络的内部数据和导纳矩阵函数，潮流和全部导数自己写，直接解非线性规划。
本模块不使用任何被测模型的代码。最终方案是否合规，仍由 acopt.ACModel 的完整潮流检查和独立校验器判定。

监视量的顺序：母线电压、支路首端视在功率、支路末端视在功率、各机组无功、平衡机无功、平衡机有功。
"""
import copy
import warnings

import numpy as np
import pandapower as pp
from pandapower.pypower.makeYbus import makeYbus
from scipy.optimize import minimize

from .acopt import ACModel

warnings.filterwarnings("ignore")
BR_STATUS = 10


FEAS_TOL = 1e-7        # 自测的归一化余量不低于 −1e-7 视为可行（与第一阶段的判据相同）
BOX0 = 0.5             # 有界步长的初始方框半宽（归一化变量：数据中心和机组有功 50 MW，电压设定值 0.05 标幺）
BOX_MIN = 1e-5         # 方框缩到这么小还不行就停止（0.001 MW）
MAX_SEG = 80           # 最多推进的段数


class FastAC:
    def __init__(self, model: ACModel):
        self.m = model
        n = copy.deepcopy(model.net)                      # 含数据中心那个负荷（功率为 0）
        if len(n.shunt) or len(n.sgen) or len(n.ward) or len(n.xward) or len(n.impedance) or len(n.trafo3w):
            raise NotImplementedError("本模块只支持由线路、双绕组变压器、负荷、gen 和一个 ext_grid 组成的网络")
        pp.runpp(n, enforce_q_lims=False, init="flat", max_iteration=60)
        ppc = n["_ppc"]
        self.base = float(ppc["baseMVA"])
        self.ppc_bus, self.ppc_branch = ppc["bus"].copy(), ppc["branch"].copy()
        look = n["_pd2ppc_lookups"]
        bl = look["bus"]
        self.nb = self.ppc_bus.shape[0]
        if self.nb != len(n.bus):
            raise NotImplementedError("母线被合并或有停运母线，本模块不支持")
        self.pd2ppc = {int(b): int(bl[b]) for b in n.bus.index}
        self.bus_order = [int(b) for b in n.bus.index]    # 输出电压时按 pandapower 的母线顺序
        self.vidx = np.array([self.pd2ppc[b] for b in self.bus_order])
        ls, le = look["branch"]["line"]
        ts, te = look["branch"]["trafo"]
        if le - ls != len(n.line) or te - ts != len(n.trafo):
            raise NotImplementedError("支路数目与内部数据不一致")
        self.bidx = {("line", int(i)): ls + k for k, i in enumerate(n.line.index)}
        self.bidx.update({("trafo", int(i)): ts + k for k, i in enumerate(n.trafo.index)})
        self.br_rows = np.array([self.bidx[b] for b in model.branches])
        self.f = self.ppc_branch[:, 0].real.astype(int)
        self.t = self.ppc_branch[:, 1].real.astype(int)
        self.gen_bus = np.array([self.pd2ppc[int(b)] for b in n.gen.bus.values])
        self.slack = self.pd2ppc[int(n.ext_grid.bus.iloc[0])]
        self.dcbus = self.pd2ppc[int(model.bus)]
        setbus = np.r_[self.gen_bus, self.slack]
        self.setbus = setbus
        self.pq = np.array([b for b in range(self.nb) if b not in set(setbus.tolist())])
        self.ns = np.array([b for b in range(self.nb) if b != self.slack])
        self.pos_ns = {b: k for k, b in enumerate(self.ns)}
        self.pos_pq = {b: k for k, b in enumerate(self.pq)}
        # 背景负荷（不含数据中心）
        self.Pl, self.Ql = np.zeros(self.nb), np.zeros(self.nb)
        for i, r in n.load.iterrows():
            if i == model.dc or not r.in_service:
                continue
            self.Pl[self.pd2ppc[int(r.bus)]] += r.p_mw * r.scaling
            self.Ql[self.pd2ppc[int(r.bus)]] += r.q_mvar * r.scaling
        self.ng, self.nx = model.ng, model.nx
        self.nbr = len(model.branches)
        self._Y = {}
        self._warm = {}

    # ---------- 导纳矩阵 ----------
    def _mats(self, outage):
        if outage not in self._Y:
            br = self.ppc_branch.copy()
            if outage is not None:
                br[self.bidx[(outage[0], int(outage[1]))], BR_STATUS] = 0
            Y, Yf, Yt = makeYbus(self.base, self.ppc_bus, br)
            self._Y[outage] = (np.asarray(Y.todense()), np.asarray(Yf.todense()), np.asarray(Yt.todense()))
        return self._Y[outage]

    # ---------- 潮流 ----------
    def _spec(self, x):
        P, Q = -self.Pl.copy(), -self.Ql.copy()
        P[self.dcbus] -= x[0]
        Q[self.dcbus] -= x[0] * self.m.tanphi
        P[self.gen_bus] += x[1:1 + self.ng]
        return P / self.base, Q / self.base

    @staticmethod
    def _dS(Y, V):
        I = Y @ V
        Vn = V / np.abs(V)
        dVm = (V[:, None] * np.conj(Y * Vn[None, :])) + np.diag(np.conj(I) * Vn)
        dVa = 1j * V[:, None] * np.conj(np.diag(I) - Y * V[None, :])
        return dVa, dVm, I

    def solve(self, x, outage, tol=1e-10, maxit=40):
        """牛顿法潮流。返回复电压和最后一次的雅可比因子；不收敛返回 None。"""
        Y = self._mats(outage)[0]
        Ps, Qs = self._spec(x)
        ns, pq = self.ns, self.pq
        Vm, Va = np.ones(self.nb), np.zeros(self.nb)
        w = self._warm.get(outage)
        if w is not None:
            Va, Vm = w[0].copy(), w[1].copy()
        Vm[self.setbus] = x[1 + self.ng:]
        for attempt in range(2):
            for _ in range(maxit):
                V = Vm * np.exp(1j * Va)
                dVa, dVm, I = self._dS(Y, V)
                S = V * np.conj(I)
                F = np.r_[S.real[ns] - Ps[ns], S.imag[pq] - Qs[pq]]
                J = np.block([[dVa.real[np.ix_(ns, ns)], dVm.real[np.ix_(ns, pq)]], [dVa.imag[np.ix_(pq, ns)], dVm.imag[np.ix_(pq, pq)]]])
                if np.abs(F).max() < tol:
                    if (not np.isfinite(V).all()) or Vm.min() < 0.3:
                        break
                    self._warm[outage] = (Va.copy(), Vm.copy())
                    return V, J, dVa, dVm, I
                try:
                    dz = np.linalg.solve(J, -F)
                except np.linalg.LinAlgError:
                    break
                lam, f0 = 1.0, np.abs(F).max()
                while lam > 1e-3:
                    Va2, Vm2 = Va.copy(), Vm.copy()
                    Va2[ns] += lam * dz[:len(ns)]
                    Vm2[pq] += lam * dz[len(ns):]
                    V2 = Vm2 * np.exp(1j * Va2)
                    S2 = V2 * np.conj(Y @ V2)
                    if np.abs(np.r_[S2.real[ns] - Ps[ns], S2.imag[pq] - Qs[pq]]).max() < f0:
                        break
                    lam *= 0.5
                Va, Vm = Va2, Vm2
                if not np.isfinite(Vm).all():
                    break
            # 热启动失败时，从平启动再试一次
            Vm, Va = np.ones(self.nb), np.zeros(self.nb)
            Vm[self.setbus] = x[1 + self.ng:]
        self._warm.pop(outage, None)
        return None

    # ---------- 监视量及其导数 ----------
    def evaluate(self, x, outage, jac=True):
        r = self.solve(x, outage)
        if r is None:
            return None
        V, J, dVa, dVm, I = r
        Y, Yf, Yt = self._mats(outage)
        f, t, rows = self.f[self.br_rows], self.t[self.br_rows], self.br_rows
        If, It = Yf[rows] @ V, Yt[rows] @ V
        Sf, St = V[f] * np.conj(If) * self.base, V[t] * np.conj(It) * self.base
        Sb = V * np.conj(I) * self.base
        tan = self.m.tanphi
        Ql_tot, Pl_tot = self.Ql.copy(), self.Pl.copy()
        Ql_tot[self.dcbus] += x[0] * tan
        Pl_tot[self.dcbus] += x[0]
        qg = Sb.imag[self.gen_bus] + Ql_tot[self.gen_bus]
        qe = Sb.imag[self.slack] + Ql_tot[self.slack]
        pe = Sb.real[self.slack] + Pl_tot[self.slack]
        y = np.r_[np.abs(V)[self.vidx], np.abs(Sf), np.abs(St), qg, qe, pe]
        if not jac:
            return y
        ns, pq, nx, ng = self.ns, self.pq, self.nx, self.ng
        dF = np.zeros((len(ns) + len(pq), nx))
        if self.dcbus != self.slack:
            dF[self.pos_ns[self.dcbus], 0] = 1.0 / self.base
        if self.dcbus in self.pos_pq:
            dF[len(ns) + self.pos_pq[self.dcbus], 0] = tan / self.base
        for k, b in enumerate(self.gen_bus):
            dF[self.pos_ns[b], 1 + k] = -1.0 / self.base
        for k, b in enumerate(self.setbus):
            dF[:len(ns), 1 + ng + k] = dVm.real[ns, b]
            dF[len(ns):, 1 + ng + k] = dVm.imag[pq, b]
        dz = -np.linalg.solve(J, dF)
        dm, da = np.zeros((self.nb, nx)), np.zeros((self.nb, nx))
        da[ns] = dz[:len(ns)]
        dm[pq] = dz[len(ns):]
        for k, b in enumerate(self.setbus):
            dm[b, 1 + ng + k] = 1.0
        dV = (V / np.abs(V))[:, None] * dm + 1j * V[:, None] * da
        dSf = (dV[f] * np.conj(If)[:, None] + V[f][:, None] * np.conj(Yf[rows] @ dV)) * self.base
        dSt = (dV[t] * np.conj(It)[:, None] + V[t][:, None] * np.conj(Yt[rows] @ dV)) * self.base
        dAf = (np.conj(Sf)[:, None] * dSf).real / np.maximum(np.abs(Sf), 1e-9)[:, None]
        dAt = (np.conj(St)[:, None] * dSt).real / np.maximum(np.abs(St), 1e-9)[:, None]
        dSb = (dV * np.conj(I)[:, None] + V[:, None] * np.conj(Y @ dV)) * self.base
        dqg = dSb.imag[self.gen_bus].copy()
        dqe = dSb.imag[self.slack].copy()
        dpe = dSb.real[self.slack].copy()
        for k, b in enumerate(self.gen_bus):
            if b == self.dcbus:
                dqg[k, 0] += tan
        if self.slack == self.dcbus:
            dqe[0] += tan
            dpe[0] += 1.0
        Jy = np.vstack([dm[self.vidx], dAf, dAt, dqg, dqe[None, :], dpe[None, :]])
        if outage is not None:                            # 停运的那条支路不考核
            k = self.m.branches.index((outage[0], int(outage[1])))
            nbv = self.nb
            y[nbv + k] = y[nbv + self.nbr + k] = 0.0
            Jy[nbv + k] = Jy[nbv + self.nbr + k] = 0.0
        return y, Jy

    def bounds(self, outage):
        lo, hi = self.m.bounds(outage)                    # acopt 的顺序：电压、支路（两端取大）、机组无功、平衡机无功、平衡机有功
        nb, nl = self.nb, self.nbr
        return (np.r_[lo[:nb], lo[nb:nb + nl], lo[nb:nb + nl], lo[nb + nl:]], np.r_[hi[:nb], hi[nb:nb + nl], hi[nb:nb + nl], hi[nb + nl:]])

    def scale(self):
        return np.r_[np.full(self.nb, 0.01), np.ones(2 * self.nbr), np.ones(self.ng + 2)]

    # ---------- 约束的整体计算 ----------
    def cons(self, x, margin, jac=True):
        """返回 g(x) ≥ 0 形式的约束值（已按量纲归一并扣除缓冲）及其雅可比。某个情形不收敛时该情形的约束记为 −50。"""
        G, JG, sc = [], [], self.scale()
        for o in self.m.outages:
            lo, hi = self.bounds(o)
            keep_lo = lo > -1e4
            r = self.evaluate(x, o, jac)
            if r is None:
                G.append(np.full(len(hi) + int(keep_lo.sum()), -50.0))
                if jac:
                    JG.append(np.zeros((len(hi) + int(keep_lo.sum()), self.nx)))
                continue
            y, Jy = r if jac else (r, None)
            G.append(np.r_[(hi - y) / sc - margin, ((y - lo) / sc - margin)[keep_lo]])
            if jac:
                JG.append(np.vstack([-Jy / sc[:, None], (Jy / sc[:, None])[keep_lo]]))
        return np.concatenate(G), (np.vstack(JG) if jac else None)

    # ---------- 非线性规划 ----------
    def nlp(self, x0, margin=0.001, maxiter=300, log=lambda s: None, fix_dc=None):
        """最大化数据中心功率。先求一个可行点（最小化最大越限），再推高功率。返回 (x, 自测的最小余量)。"""
        sc_x = np.r_[100.0, np.full(self.ng, 100.0), np.full(self.ng + 1, 0.1)]
        lb, ub = self.m.lb / sc_x, np.where(np.isinf(self.m.ub), 3000.0, self.m.ub) / sc_x
        cache = {}

        def gj(z):
            k = z.tobytes()
            if cache.get("k") != k:
                g, J = self.cons(z * sc_x, margin)
                cache.update(k=k, g=g, J=J * sc_x[None, :])
            return cache["g"], cache["J"]

        z = np.clip(np.array(x0, float) / sc_x, lb, ub)
        # 第一阶段：变量 (z, t)，最小化 t，约束 g(z) + t ≥ 0。t 为归一化的最大越限。
        g0 = gj(z)[0]
        if g0.min() < -1e-7 or fix_dc is not None:
            z1 = np.r_[z, max(0.0, -g0.min()) + 1.0]
            b1 = list(zip(lb, ub)) + [(0.0, None)]
            if fix_dc is not None:
                b1[0] = (fix_dc / sc_x[0], fix_dc / sc_x[0])
                z1[0] = fix_dc / sc_x[0]
            elif z1[0] * sc_x[0] > 1.0:
                z1[0] = 0.0                               # 先在不接数据中心的情况下找可行点
            r1 = minimize(lambda v: v[-1], z1, jac=lambda v: np.r_[np.zeros(self.nx), 1.0], bounds=b1, method="SLSQP",
                          constraints=[dict(type="ineq", fun=lambda v: gj(v[:-1])[0] + v[-1], jac=lambda v: np.hstack([gj(v[:-1])[1], np.ones((len(g0), 1))]))],
                          options=dict(maxiter=maxiter, ftol=1e-10))
            z = np.clip(r1.x[:-1], lb, ub)
            log(f"  第一阶段：最大越限 {r1.x[-1]:.3e}，迭代 {r1.nit}")
            if fix_dc is not None:
                return z * sc_x, float(gj(z)[0].min())
        bnd = list(zip(lb, ub))
        r2 = minimize(lambda v: -v[0], z, jac=lambda v: np.r_[-1.0, np.zeros(self.nx - 1)], bounds=bnd, method="SLSQP",
                      constraints=[dict(type="ineq", fun=lambda v: gj(v)[0], jac=lambda v: gj(v)[1])], options=dict(maxiter=maxiter, ftol=1e-11))
        z_start = z.copy()
        z = np.clip(r2.x, lb, ub)
        gmin = float(gj(z)[0].min())
        log(f"  第二阶段：数据中心 {z[0] * sc_x[0]:.4f} MW，自测最小余量 {gmin:.2e}，迭代 {r2.nit}，{r2.message}")
        if gmin >= -FEAS_TOL:
            return z * sc_x, gmin
        # 第二阶段落在了不可行点（典型情形：最优点靠近最大可送功率，一步迈进潮流无解的区域，那里约束没有导数可用）。
        # 退回第一阶段得到的可行点，改用有界步长逐段推进，见 _bounded_phase2。物理模型、约束和缓冲都不变。
        g_start = float(gj(z_start)[0].min())
        if g_start < -FEAS_TOL:
            return z * sc_x, gmin                         # 连可行的出发点都没有，如实返回，由调用方的完整潮流复核判定
        z, gmin = self._bounded_phase2(z_start, g_start, gj, lb, ub, maxiter, log)
        return z * sc_x, gmin

    def _bounded_phase2(self, z, gz, gj, lb, ub, maxiter, log):
        """有界步长的第二阶段。每一段只允许各变量在当前可行点附近的一个方框内变动，在方框内求解同一个问题：
        结果可行且功率更高就接受，并以它为新的出发点；结果不可行就把方框减半，从上一个可行点重来。
        始终保留见过的功率最高的可行点，失败的迭代不会覆盖它。方框不再起作用（解落在方框内部）或方框缩到很小时停止。"""
        box, n_ok, n_back = BOX0, 0, 0
        for _ in range(MAX_SEG):
            lo, hi = np.maximum(lb, z - box), np.minimum(ub, z + box)
            r = minimize(lambda v: -v[0], z, jac=lambda v: np.r_[-1.0, np.zeros(self.nx - 1)], bounds=list(zip(lo, hi)), method="SLSQP",
                         constraints=[dict(type="ineq", fun=lambda v: gj(v)[0], jac=lambda v: gj(v)[1])], options=dict(maxiter=maxiter, ftol=1e-11))
            zn = np.clip(r.x, lo, hi)
            gn = float(gj(zn)[0].min())
            if gn < -FEAS_TOL or zn[0] < z[0] - 1e-12:    # 不可行，或者没有更好：退回，方框减半
                box, n_back = box / 2, n_back + 1
                if box < BOX_MIN:
                    break
                continue
            gain = zn[0] - z[0]
            at_box = bool(np.any((np.abs(zn - lo) < 1e-9) & (lo > lb + 1e-12)) or np.any((np.abs(zn - hi) < 1e-9) & (hi < ub - 1e-12)))
            z, gz, n_ok = zn, gn, n_ok + 1
            if not at_box or gain < 1e-9:                 # 解在方框内部：方框已不起作用，这就是原问题的一个局部解
                break
        log(f"  第二阶段（有界步长）：数据中心 {z[0] * 100.0:.4f} MW，自测最小余量 {gz:.2e}，接受 {n_ok} 段，退回 {n_back} 次")
        return z, gz
