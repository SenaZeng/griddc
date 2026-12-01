"""运行方案相对安全域的位置：静态安全距离在本问题上的推广（试算用，不参与判分）。

出处：静态安全距离（陈思捷、陈启鑫、夏清等，2013、2015）把运行点到安全域各边界的欧氏距离作为安全裕度；
其 N-1 版本对域内的点给出到边界的最短距离，对域外的点给出回到域内所需的最小调整。
原文用直流模型、只含线路有功约束、空间是发电机有功。这里推广到：交流模型；电压、无功、视在功率、平衡机约束；
空间是 20 个决策量；预防性 N-1（一份方案同时落在全部情形的域里，即各情形安全域的交集）。

两个量：
  radius   域内方案的一阶安全半径：把每条约束在该点线性化，取到最近一个超平面的距离。对线性化模型是精确的，
           对原来的非线性域只是局部指标。方案在域外时为负（按最严重的一条约束计）。
  restore  域外方案回到域内所需的最小调整：一个非线性规划的局部解，所以是真实最短距离的一个上估计。

量纲：决策量里既有 MW 又有标幺电压，直接求欧氏距离没有意义。这里每个量除以它自己的取值范围
（机组有功除以上下限之差，电压设定除以 0.10，数据中心功率除以给定的参考容量）。这是一种约定，换一种约定数值会变。

mw_only=True（文档 15 的 2026-12-01 登记，并列报告的候选）：只在有功量上量距离，单位 MW，不做归一化。
  读过原文的六篇静态安全距离文献（陈思捷等、肖峻等）的空间都是单一量纲（MW 或 MVA），都不涉及混合量纲的归一化（别的文献里是否有类似做法没有查）；
  这个口径与陈思捷等（2015）"消除越限所需的发电调整量"可以直接对照。
  restore  目标是数据中心功率和各机组有功的调整量的欧氏范数（MW）；电压设定值可以自由调整，不计入距离，另报它动了多少。
  radius   各约束线性化后，只沿有功方向（电压设定值不动）到最近超平面的距离（MW）。对有功不敏感的约束不参加比较。
  平衡机的有功不是决策量，它随方案变化的部分不计入距离，这一点与原文（全部发电机出力都是坐标）不同。
"""
import numpy as np
from scipy.optimize import minimize

from .acnlp import FastAC


def ranges(F: FastAC, dc_ref: float) -> np.ndarray:
    m = F.m
    r = np.r_[dc_ref, m.ub[1:1 + m.ng] - m.lb[1:1 + m.ng], m.ub[1 + m.ng:] - m.lb[1 + m.ng:]]
    return np.where(r > 0, r, 1.0)


def radius(F: FastAC, x, dc_ref: float, mw_only: bool = False) -> dict:
    """一阶安全半径。返回最小值、对应的约束和情形，以及每个情形各自的最小值。mw_only：只沿有功方向，单位 MW。"""
    m, rg, lab = F.m, ranges(F, dc_ref), None
    names = [f"V@bus_{b}" for b in F.bus_order] + [f"Sf@{t}_{i}" for t, i in m.branches] + [f"St@{t}_{i}" for t, i in m.branches] + \
            [f"Q@gen_{i}" for i in range(m.ng)] + ["Q@ext_grid_0", "P@ext_grid_0"]
    best, per_state, failed = (np.inf, None, None), {}, []
    for o in m.outages:
        r = F.evaluate(np.asarray(x, float), o)
        key = "base" if o is None else f"{o[0]}_{o[1]}"
        if r is None:
            failed.append(key)
            continue
        y, J = r
        lo, hi = F.bounds(o)
        gn = np.linalg.norm(J[:, :1 + m.ng], axis=1) if mw_only else np.linalg.norm(J * rg[None, :], axis=1)
        d = np.full(len(y), np.inf)
        for slack, ok in ((hi - y, hi < 1e4), (y - lo, lo > -1e4)):
            cand = np.where(ok & (gn > 1e-12), slack / np.maximum(gn, 1e-12), np.inf)
            d = np.minimum(d, cand)
        if o is not None:
            k = m.branches.index((o[0], int(o[1])))
            d[F.nb + k] = d[F.nb + F.nbr + k] = np.inf
        j = int(np.argmin(d))
        per_state[key] = (float(d[j]), names[j])
        if d[j] < best[0]:
            best = (float(d[j]), names[j], key)
    return dict(radius=best[0] if not failed else float("-inf"), where=best[1], state=best[2], per_state=per_state, not_converged=failed)


def restore(F: FastAC, x0, x_feasible, dc_ref: float, fix_dc: bool = False, maxiter: int = 400, mw_only: bool = False) -> dict:
    """域外方案回到域内的最小调整（局部解）。x_feasible 是一份已知合规的方案，用作出发点。
    fix_dc=True 时不许改数据中心功率（只调机组和电压）；这在所报功率超过可接入容量时无解。"""
    m, rg = F.m, ranges(F, dc_ref)
    x0 = np.asarray(x0, float)
    lb, ub = m.lb.copy(), np.where(np.isinf(m.ub), 3000.0, m.ub)
    if fix_dc:
        lb[0] = ub[0] = x0[0]
    z0, zl, zu = x0 / rg, lb / rg, ub / rg
    nmw = 1 + m.ng
    # 目标里各坐标的权重。默认是归一化之后等权；mw_only 时有功量按 MW 计（权重为取值范围的平方，抵消归一化），
    # 电压设定值只留一个很小的权重，使问题有唯一解；它不计入报告的距离
    # （目标整体除以最大取值范围的平方，只为数值上好解，不改变最优解）
    w = np.r_[(rg[:nmw] / rg[:nmw].max()) ** 2, np.full(len(rg) - nmw, 1e-4)] if mw_only else np.ones(len(rg))
    cache = {}

    def gj(z):
        k = z.tobytes()
        if cache.get("k") != k:
            g, J = F.cons(z * rg, 0.0)
            cache.update(k=k, g=g, J=J * rg[None, :])
        return cache["g"], cache["J"]

    start = np.clip(np.asarray(x_feasible, float) / rg, zl, zu)
    if fix_dc:                                            # 出发点的功率被改掉了，先求一个该功率下的可行点
        xs, gmin = F.nlp(start * rg, margin=0.0, fix_dc=float(x0[0]))
        if gmin < -1e-6:
            return dict(found=False, reason="该功率下没有找到合规方案")
        start = np.clip(xs / rg, zl, zu)
    res = minimize(lambda z: 0.5 * float((w * (z - z0)) @ (z - z0)), start, jac=lambda z: w * (z - z0), bounds=list(zip(zl, zu)), method="SLSQP",
                   constraints=[dict(type="ineq", fun=lambda z: gj(z)[0], jac=lambda z: gj(z)[1])], options=dict(maxiter=maxiter, ftol=1e-12))
    z = np.clip(res.x, zl, zu)
    gmin = float(gj(z)[0].min())
    x = z * rg
    dx = x - x0
    ng = m.ng
    dist = float(np.linalg.norm(dx[:nmw])) if mw_only else float(np.linalg.norm(z - z0))
    return dict(found=gmin >= -1e-6, distance=dist, unit="MW" if mw_only else "normalized", self_check_min_margin=gmin, x=x,
                d_dc_mw=float(dx[0]), sum_abs_dp_mw=float(np.abs(dx[1:1 + ng]).sum()), max_abs_dv_pu=float(np.abs(dx[1 + ng:]).max()),
                n_gen_moved=int((np.abs(dx[1:1 + ng]) > 0.5).sum()), n_v_moved=int((np.abs(dx[1 + ng:]) > 5e-4).sum()))
