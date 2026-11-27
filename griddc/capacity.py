"""刚性接入容量与柔性接入容量。

关键化简：数据中心在某一小时的用电 P_dc(t) 是一个标量，
所以该小时所有线路限额和发电充裕性约束，可以合并成一个上限 U(t)，称为"小时裕度"。
  刚性容量 = 全年 U(t) 的最小值
  柔性容量 = 一个只有 T 行网络约束的线性规划
"""
import numpy as np
from scipy import sparse
from scipy.optimize import linprog

TOL = 1e-9


def hourly_headroom(bg: dict, bus: int, reserve_margin: float = 0.0) -> dict:
    """计算在 pandapower 母线 bus 接入负荷时，每小时可接入功率的上限 U(t)。"""
    k = int(np.where(bg["pp_bus"] == bus)[0][0])
    col = int(bg["col"][k])
    e = np.zeros(bg["ptdf"].shape[1])
    e[col] = 1.0
    # 灵敏度：该母线每增加 1 MW 负荷（发电按份额跟随），各支路潮流的变化
    s = bg["ptdf"] @ (bg["share"] - e)

    h, f0p, F = bg["h"], bg["f0_peak"], bg["limits"]
    f0 = np.outer(h, f0p)  # 小时数 × 支路数
    if np.any(np.abs(f0) > F + 1e-6):
        raise ValueError("背景状态本身已越限，请检查 load_scale / rating_scale")

    with np.errstate(divide="ignore", invalid="ignore"):
        ub = np.where(s > TOL, (F - f0) / s, np.where(s < -TOL, (-F - f0) / s, np.inf))
    ub = np.where(np.isfinite(ub), ub, np.inf)
    br = ub.argmin(axis=1)
    u_net = ub.min(axis=1)

    # 发电充裕性：总负荷不超过可用装机
    u_adq = float(bg["gen_cap_total"]) / (1.0 + reserve_margin) - h * bg["load_peak"].sum()

    U = np.minimum(u_net, u_adq)
    by_network = u_net <= u_adq
    return dict(U=U, u_net=u_net, u_adq=u_adq, branch=br, by_network=by_network, sens=s)


def rigid_capacity(hr: dict, bg: dict) -> dict:
    """恒定用电时的最大可接入容量，以及是哪个小时、哪个约束卡住的。"""
    t = int(hr["U"].argmin())
    binding = str(bg["branch_names"][hr["branch"][t]]) if hr["by_network"][t] else "generation_adequacy"
    return dict(p_rigid=float(max(hr["U"][t], 0.0)), hour=t, binding=binding)


def flexible_capacity(U: np.ndarray, eps: float, phi: float, rho: float, deadline_h: float) -> dict:
    """柔性接入容量（线性规划）。

    变量：P（额定容量），c[t]（推迟的功率），r[t]（补算的功率），E[t]（积压电量）
    约束：
      P - c[t] + r[t] <= U[t]            每小时实际用电不超过小时裕度
      c[t] <= phi * P                    只有一部分任务可推迟
      r[t] <= rho * P                    补算受备用算力限制
      E[t+1] = E[t] + c[t] - r[t]        积压动态，首尾为 0（推迟的都要补回来）
      E[t] <= phi * P * deadline_h       截止时间的近似
      sum(c) <= eps * P * T              年度可推迟电量预算
    """
    T = len(U)
    U = np.maximum(U, 0.0)
    iP, ic, ir, iE = 0, 1, 1 + T, 1 + 2 * T
    n = 1 + 2 * T + (T + 1)
    ar = np.arange(T)
    one = np.ones(T)

    def block(rows, cols, vals, nrow):
        return sparse.csr_matrix((np.concatenate(vals), (np.concatenate(rows), np.concatenate(cols))), shape=(nrow, n))

    zP = np.zeros(T, dtype=int)
    A_net = block([ar, ar, ar], [zP + iP, ic + ar, ir + ar], [one, -one, one], T)
    A_c = block([ar, ar], [ic + ar, zP + iP], [one, -phi * one], T)
    A_r = block([ar, ar], [ir + ar, zP + iP], [one, -rho * one], T)
    A_E = block([ar, ar], [iE + 1 + ar, zP + iP], [one, -phi * deadline_h * one], T)
    A_bud = sparse.csr_matrix(
        (np.concatenate([one, [-eps * T]]), (np.zeros(T + 1, dtype=int), np.concatenate([ic + ar, [iP]]))), shape=(1, n)
    )
    A_ub = sparse.vstack([A_net, A_c, A_r, A_E, A_bud], format="csr")
    b_ub = np.concatenate([U, np.zeros(3 * T + 1)])

    A_eq = block([ar, ar, ar, ar], [iE + 1 + ar, iE + ar, ic + ar, ir + ar], [one, -one, -one, one], T)
    b_eq = np.zeros(T)

    bounds = [(0, None)] * n
    bounds[iE] = (0, 0)       # 年初无积压
    bounds[iE + T] = (0, 0)   # 年末清零

    cost = np.zeros(n)
    cost[iP] = -1.0
    cost[ic : ic + T] = 1e-7  # 极小的惩罚，避免无意义的推迟再补算

    res = linprog(cost, A_ub=A_ub, b_ub=b_ub, A_eq=A_eq, b_eq=b_eq, bounds=bounds, method="highs")
    if res.status != 0:
        raise RuntimeError(f"线性规划求解失败：{res.message}")

    x = res.x
    P = float(x[iP])
    c = x[ic : ic + T]
    r = x[ir : ir + T]
    E = x[iE : iE + T + 1]
    on = c > 1e-6
    return dict(
        p_flex=P,
        profile=P - c + r,
        c=c,
        r=r,
        hours_deferred=int(on.sum()),
        max_defer_mw=float(c.max()),
        energy_deferred_mwh=float(c.sum()),
        deferred_share=float(c.sum() / (P * T)) if P > 0 else 0.0,
        max_backlog_mwh=float(E.max()),
        peak_draw_mw=float((P - c + r).max()),
    )
