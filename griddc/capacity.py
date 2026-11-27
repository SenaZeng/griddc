"""刚性接入容量与柔性接入容量。

关键化简：数据中心在某一小时的用电 P_dc(t) 是一个标量，
所以该小时所有线路限额和发电约束，可以合并成一个上限 U(t)，称为"小时裕度"。
  刚性容量 = 全年 U(t) 的最小值
  柔性容量 = 一个只有 T 行网络约束的线性规划

发电跟随规则决定 U(t) 怎么算：
  proportional  各电厂按装机比例平摊负荷变化（最简单，但会让出口受限的电厂硬加码）
  redispatch    调度员可自由安排各电厂出力，只要线路和机组都不越限（安全约束调度）
                对"求容量"来说，电价高低无关紧要，只关心是否存在一种可行的发电安排。
"""
import numpy as np
from scipy import sparse
from scipy.optimize import linprog

TOL = 1e-9
DISPATCH_RULES = ("proportional", "redispatch")


def _bus_col(bg: dict, bus: int) -> int:
    k = int(np.where(bg["pp_bus"] == bus)[0][0])
    return int(bg["col"][k])


class Headroom:
    """某条母线、某种发电规则下的小时裕度计算器。

    因为背景负荷按同一条曲线 h(t) 缩放，裕度只取决于负荷水平 h，记作 U(h)。
    网络约束统一写成 |M × 节点注入| <= F，其中 M 的每一行对应
    "某种运行状态（正常，或某条支路断开）下某条支路的潮流"。
    """

    def __init__(self, bg: dict, bus: int, dispatch: str = "proportional", reserve_margin: float = 0.0):
        if dispatch not in DISPATCH_RULES:
            raise ValueError(f"未知的发电规则 {dispatch}，可选 {DISPATCH_RULES}")
        self.bg, self.bus, self.dispatch = bg, bus, dispatch
        self.col = _bus_col(bg, bus)
        fin = np.isfinite(bg["cons_F"])
        self.M = bg["cons_M"][fin]
        self.F = bg["cons_F"][fin]
        self.names = bg["cons_names"][fin]
        self.load_tot = float(bg["load_peak"].sum())
        self.cap_avail = float(bg["gen_cap_total"]) / (1.0 + reserve_margin)
        self.a_b = self.M[:, self.col]            # 该母线注入 1 MW 对各约束行潮流的影响
        self.fl = self.M @ bg["load_peak"]        # 峰值负荷对各约束行潮流的影响
        self.base_violation = False               # 不接数据中心时是否已有越限
        if dispatch == "proportional":
            e = np.zeros(self.M.shape[1])
            e[self.col] = 1.0
            self.sens = self.M @ (bg["share"] - e)
            self.f0p = self.M @ (bg["share"] * self.load_tot - bg["load_peak"])
            if np.any(np.abs(self.f0p) > self.F + 1e-6):
                self.base_violation = True
        else:
            self.gcols = np.where(bg["gen_cap"] > 0)[0]
            self.gcap = bg["gen_cap"][self.gcols]
            self.A_g = self.M[:, self.gcols]
            self._build_lp()

    # ---------- proportional：解析公式 ----------
    def _ub_rows(self, h: np.ndarray) -> np.ndarray:
        """每个负荷水平、每条约束行给出的功率上限（小时数 × 约束行数）。"""
        s, F = self.sens, self.F
        f0 = np.outer(h, self.f0p)
        with np.errstate(divide="ignore", invalid="ignore"):
            ub = np.where(s > TOL, (F - f0) / s, np.where(s < -TOL, (-F - f0) / s, np.inf))
        return np.where(np.isfinite(ub), ub, np.inf)

    def _u_proportional(self, h: np.ndarray):
        out = np.empty(len(h))
        for i in range(0, len(h), 500):  # 分块计算，约束行多时节省内存
            hh = h[i : i + 500]
            out[i : i + 500] = np.minimum(self._ub_rows(hh).min(axis=1), self.cap_avail - hh * self.load_tot)
        return np.maximum(out, 0.0)

    # ---------- redispatch：每个负荷水平解一个小线性规划 ----------
    def _build_lp(self):
        ng = len(self.gcols)
        A_g, a_b = self.A_g, self.a_b
        # 变量 x = [各发电母线出力 g, 数据中心功率 p]
        # 约束行潮流 = A_g g - h*fl - a_b p，要求绝对值不超过限额
        self._A_ub = np.vstack([
            np.hstack([A_g, -a_b[:, None]]),
            np.hstack([-A_g, a_b[:, None]]),
            np.hstack([np.ones((1, ng)), np.zeros((1, 1))]),   # 总出力不超过可用装机
        ])
        self._A_eq = np.hstack([np.ones((1, ng)), -np.ones((1, 1))])  # 发电 = 背景负荷 + p
        self._bounds = [(0.0, float(c)) for c in self.gcap] + [(0.0, None)]
        self._cost = np.zeros(ng + 1)
        self._cost[-1] = -1.0

    def _b_ub(self, h: float):
        return np.concatenate([self.F + h * self.fl, self.F - h * self.fl, [self.cap_avail]])

    def _solve_max_p(self, h: float):
        return linprog(self._cost, A_ub=self._A_ub, b_ub=self._b_ub(h), A_eq=self._A_eq,
                       b_eq=[h * self.load_tot], bounds=self._bounds, method="highs")

    def _u_redispatch(self, h: np.ndarray):
        """U(h) 是 h 的凹的分段线性函数（参数线性规划的性质）。

        所以不必对每个小时都解一次：从两端开始，若中点的值正好落在两端连线上，
        说明这一段是直线，直接插值即可；否则对半细分。结果是精确的，只需解几十个小规划。
        """
        cache = {}

        def f(x: float) -> float:
            if x not in cache:
                res = self._solve_max_p(x)
                if res.status != 0:      # 不接数据中心时就找不到可行的发电安排
                    self.base_violation = True
                    cache[x] = 0.0
                else:
                    cache[x] = float(res.x[-1])
            return cache[x]

        def refine(lo: float, hi: float, depth: int):
            mid = 0.5 * (lo + hi)
            chord = 0.5 * (f(lo) + f(hi))
            if depth >= 25 or hi - lo < 1e-7 or abs(f(mid) - chord) <= 1e-6 * max(1.0, abs(chord)):
                return
            refine(lo, mid, depth + 1)
            refine(mid, hi, depth + 1)

        lo, hi = float(h.min()), float(h.max())
        if hi - lo < 1e-12:
            return np.full(len(h), f(lo))
        refine(lo, hi, 0)
        xs = np.array(sorted(cache))
        return np.interp(h, xs, np.array([cache[x] for x in xs]))

    # ---------- 对外接口 ----------
    def U(self, h) -> np.ndarray:
        """给定负荷水平 h（标量或数组），返回可接入功率上限。"""
        h = np.atleast_1d(np.asarray(h, dtype=float))
        return self._u_proportional(h) if self.dispatch == "proportional" else self._u_redispatch(h)

    def binding(self, h: float) -> str:
        """在负荷水平 h 下，是什么把裕度卡住的。"""
        if self.dispatch == "proportional":
            ub = self._ub_rows(np.array([h]))[0]
            if self.cap_avail - h * self.load_tot <= ub.min():
                return "generation_adequacy"
            return str(self.names[int(ub.argmin())])
        res = self._solve_max_p(h)
        if res.status != 0:
            return "base_infeasible"
        slack = res.ineqlin.residual
        n = len(self.F)
        tight = np.where(np.minimum(slack[:n], slack[n : 2 * n]) < 1e-5)[0]
        if len(tight):
            shown = [str(x) for x in self.names[tight][:3]]
            return "+".join(shown) + (f"+...({len(tight)})" if len(tight) > 3 else "")
        return "generation_adequacy"

    def dispatch_at(self, h: float, p: float) -> np.ndarray:
        """给定负荷水平 h 和数据中心功率 p，返回各母线（内部编号）的发电出力，供交流潮流使用。"""
        if self.dispatch == "proportional":
            return self.bg["share"] * (h * self.load_tot + p)
        # redispatch：在所有可行的发电安排里，选线路负载率最均衡（最大负载率最小）的那一种
        ng = len(self.gcols)
        A_g, a_b, F, fl = self.A_g, self.a_b, self.F, self.fl
        const = h * fl + a_b * p                       # 潮流 = A_g g - const
        A_ub = np.vstack([
            np.hstack([A_g, -F[:, None]]),             # 潮流 <= z*F
            np.hstack([-A_g, -F[:, None]]),            # -潮流 <= z*F
        ])
        b_ub = np.concatenate([const, -const])
        A_eq = np.hstack([np.ones((1, ng)), np.zeros((1, 1))])
        cost = np.zeros(ng + 1)
        cost[-1] = 1.0
        bounds = [(0.0, float(c)) for c in self.gcap] + [(0.0, None)]
        res = linprog(cost, A_ub=A_ub, b_ub=b_ub, A_eq=A_eq, b_eq=[h * self.load_tot + p], bounds=bounds, method="highs")
        if res.status != 0:
            raise RuntimeError(f"找不到可行的发电安排（h={h:.4f}, p={p:.1f}）")
        g = np.zeros(self.M.shape[1])
        g[self.gcols] = res.x[:ng]
        return g


def rigid_capacity(U: np.ndarray) -> dict:
    """恒定用电时的最大可接入容量，以及卡在哪个小时。"""
    t = int(np.argmin(U))
    return dict(p_rigid=float(max(U[t], 0.0)), hour=t)


def flexible_capacity(U: np.ndarray, eps: float, phi: float, rho: float, deadline_h: float, method: str = "highs") -> dict:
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

    res = linprog(cost, A_ub=A_ub, b_ub=b_ub, A_eq=A_eq, b_eq=b_eq, bounds=bounds, method=method)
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
