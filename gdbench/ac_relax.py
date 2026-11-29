"""交流题容量的上界：半定松弛。

把每个情形的电压向量 V 换成矩阵 W（原问题里 W = V·Vᴴ）。潮流方程和全部安全约束对 W 都是线性的或凸的，
唯一的非凸条件是 W 的秩为 1。丢掉这个条件得到一个凸问题，它的最优值不小于原问题的最大容量，所以是一个上界。
只取一部分情形求解仍然是上界（约束更少，只会更松）。

各情形共用同一套决策量：数据中心功率、各机组有功、各电压设定值的平方。这对应预防性 N-1：一份方案管所有情形。

本模块给出的是界，不是方案；它不参与判分。公式是否写对，用已知合规的方案代入核对（check_at_solution）。
"""
import numpy as np

from .acnlp import FastAC
from .acopt import ACModel


def _pieces(F: FastAC, o):
    """一个情形的数据：导纳矩阵、支路行、限额。"""
    m = F.m
    Y, Yf, Yt = F._mats(o)
    lo, hi = m.bounds(o)
    nb, nl = F.nb, F.nbr
    keep = np.array([b != ((o[0], int(o[1])) if o is not None else None) for b in m.branches])
    rows = F.br_rows[keep]
    return dict(Y=Y, Yf=Yf[rows], Yt=Yt[rows], f=F.f[rows], t=F.t[rows], slim=hi[nb:nb + nl][keep] / F.base,
                vlo=lo[:nb], vhi=hi[:nb], qlo=lo[nb + nl:nb + nl + F.ng + 1], qhi=hi[nb + nl:nb + nl + F.ng + 1],
                plo=lo[-1], phi=hi[-1])


def expressions(F: FastAC, o, W, dc, pg, lib):
    """由 W 和决策量写出各约束用到的量。lib 是 numpy 或 cvxpy，两者用同一套写法，便于用数值核对公式。"""
    d = _pieces(F, o)
    is_np = lib is np
    conjT = d["Y"].conj().T
    S = lib.diag(W @ conjT)                                           # 各节点注入的复功率（标幺）
    mul = (lambda a, b: a * b) if is_np else lib.multiply
    Sf = lib.sum(mul(W[d["f"], :], d["Yf"].conj()), axis=1)
    St = lib.sum(mul(W[d["t"], :], d["Yt"].conj()), axis=1)
    tan = F.m.tanphi
    e_dc = np.zeros(F.nb)
    e_dc[F.dcbus] = 1.0
    G = np.zeros((F.nb, F.ng))
    for k, b in enumerate(F.gen_bus):
        G[b, k] = 1.0
    p_spec = (G @ pg - F.Pl - e_dc * dc) / F.base                    # 各节点给定的有功注入
    q_load = (F.Ql + e_dc * dc * tan) / F.base                       # 各节点的无功负荷
    p_load = (F.Pl + e_dc * dc) / F.base
    return dict(d=d, S=S, Sf=Sf, St=St, p_spec=p_spec, q_load=q_load, p_load=p_load, vdiag=lib.real(lib.diag(W)))


def check_at_solution(F: FastAC, x, states=None):
    """把一份方案对应的 W = V·Vᴴ 代入松弛的各条约束，返回最大的违反量。方案合规时应当接近 0；否则说明公式写错了。"""
    worst = 0.0
    for o in (states or F.m.outages):
        r = F.solve(x, o)
        if r is None:
            return float("inf")
        V = r[0]
        W = np.outer(V, V.conj())
        e = expressions(F, o, W, x[0], x[1:1 + F.ng], np)
        d, S = e["d"], e["S"]
        res = [np.abs(S.real[F.ns] - e["p_spec"][F.ns]).max(), np.abs(S.imag[F.pq] + e["q_load"][F.pq]).max()]
        qg = (S.imag + e["q_load"])[np.r_[F.gen_bus, F.slack]] * F.base
        pe = (S.real[F.slack] + e["p_load"][F.slack]) * F.base
        res += [np.maximum(d["qlo"] - qg, qg - d["qhi"]).max(), max(d["plo"] - pe, pe - d["phi"])]
        vm = np.sqrt(e["vdiag"])[F.vidx]
        res += [np.maximum(d["vlo"] - vm, vm - d["vhi"]).max(), (np.maximum(np.abs(e["Sf"]), np.abs(e["St"])) - d["slim"]).max() * F.base]
        res.append(np.abs(vm[[list(F.vidx).index(b) for b in F.setbus]] - x[1 + F.ng:]).max())
        worst = max(worst, max(res))
    return worst


def upper_bound(model: ACModel, states=None, solver="CLARABEL", verbose=False, opts=None):
    """求容量的上界。states 为参加松弛的情形（默认全部）。返回 dict(bound, status, ...)。"""
    import cvxpy as cp
    F = FastAC(model)
    states = list(states) if states is not None else list(model.outages)
    dc_pu = cp.Variable(nonneg=True)                                  # 为了数值稳定，功率类变量用标幺值
    pg_pu = cp.Variable(F.ng)
    dc, pg = dc_pu * F.base, pg_pu * F.base
    u = cp.Variable(F.ng + 1)                                         # 各电压设定值的平方
    lb, ub = model.lb, model.ub
    cons = [pg_pu >= lb[1:1 + F.ng] / F.base, pg_pu <= ub[1:1 + F.ng] / F.base, u >= lb[1 + F.ng:] ** 2, u <= ub[1 + F.ng:] ** 2]
    gs = np.r_[F.gen_bus, F.slack]
    for o in states:
        W = cp.Variable((F.nb, F.nb), hermitian=True)
        e = expressions(F, o, W, dc, pg, cp)
        d, S = e["d"], e["S"]
        cons += [W >> 0]
        cons += [cp.real(S)[F.ns] == e["p_spec"][F.ns], cp.imag(S)[F.pq] == -e["q_load"][F.pq]]
        qg = (cp.imag(S) + e["q_load"])[gs]
        pe = cp.real(S)[F.slack] + e["p_load"][F.slack]
        fin = d["qlo"] > -1e4
        if fin.any():
            cons += [qg[np.where(fin)[0]] >= d["qlo"][fin] / F.base, qg[np.where(fin)[0]] <= d["qhi"][fin] / F.base]
        cons += [pe >= d["plo"] / F.base, pe <= d["phi"] / F.base]
        vlo, vhi = np.zeros(F.nb), np.zeros(F.nb)
        vlo[F.vidx], vhi[F.vidx] = d["vlo"], d["vhi"]
        cons += [e["vdiag"] >= vlo ** 2, e["vdiag"] <= vhi ** 2, e["vdiag"][F.setbus] == u]
        cons += [cp.abs(e["Sf"]) <= d["slim"], cp.abs(e["St"]) <= d["slim"]]
    prob = cp.Problem(cp.Maximize(dc_pu), cons)
    try:
        prob.solve(solver=solver, verbose=verbose, **(opts or {}))
    except cp.error.SolverError as ex:
        return dict(bound=None, status=f"solver_error: {ex}", n_states=len(states), solver=solver)
    ok = prob.status in ("optimal", "optimal_inaccurate") and prob.value is not None
    return dict(bound=float(prob.value) * F.base if ok else None, status=prob.status, n_states=len(states), solver=solver,
                solve_seconds=float(getattr(prob.solver_stats, "solve_time", 0.0) or 0.0))
