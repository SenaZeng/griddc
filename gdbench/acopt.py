"""交流试验题 AC01 的模型与参考解（逐次线性规划）。

口径见 docs/09_ac_precheck_and_definition.md 第四节，全部做成参数，便于审定后调整：
- 平衡机承担基态和各停运情形下的功率差额；其余机组有功在停运前后不变。
- 潮流不做无功到限切换；任何情形下机组无功超限即不可行。
- 数据中心为恒功率负荷，功率因数固定。
- 支路按视在功率两端考核；事故后限额 = 正常限额 × emerg_factor。
- 基态和停运情形各有一档电压范围。

参考解不保证全局最优，只是"目前已知的最好可行解"。
"""
import contextlib
import copy
import io
import warnings

import networkx as nx
import numpy as np
import pandapower as pp
from scipy.optimize import linprog

warnings.filterwarnings("ignore")

# q_switch=True：机组无功到限后保持在限值上，不再维持电压设定值（pandapower 的 enforce_q_lims）。
# q_switch=False：不切换，任何机组无功超限即不可行。
# relax_vq=True：对照用。放开母线电压和机组无功的运行限额（只留很宽的数值边界），其余不变。
DEFAULT = dict(pf=0.95, emerg_factor=1.2, v_base=(0.95, 1.05), v_cont=(0.90, 1.10), v_set=(0.95, 1.05), q_switch=False, relax_vq=False, relax_v=False, relax_q=False)
# relax_v / relax_q：只放开母线电压运行限额 / 只放开机组无功限额（用于分辨是哪一类约束在起作用）；relax_vq 等于两者都放开。


_POOL_MODEL = None


def _lin_state(a):
    return _POOL_MODEL._lin_one(*a)


class ACModel:
    def __init__(self, net, bus: int, **rules):
        self.rules = dict(DEFAULT, **rules)
        self.net = copy.deepcopy(net)
        n = self.net
        if len(n.sgen) or n.gen.bus.duplicated().any() or len(n.ext_grid) != 1:
            raise ValueError("本模型要求每条发电母线只有一台机组，且没有 sgen")
        self.bus = bus
        self.tanphi = float(np.tan(np.arccos(self.rules["pf"])))
        self.dc = pp.create_load(n, bus, p_mw=0.0, q_mvar=0.0, name="datacenter")
        self.ng = len(n.gen)
        vn = n.bus.vn_kv
        self.branches = [("line", i) for i in n.line.index] + [("trafo", i) for i in n.trafo.index]
        self.names = [f"{t}_{i}" for t, i in self.branches]
        self.normal = np.r_[np.sqrt(3) * vn.loc[n.line.from_bus].values * n.line.max_i_ka.values, n.trafo.sn_mva.values]
        self.emerg = self.normal * self.rules["emerg_factor"]
        self.outages = [None] + [b for b in self.branches if self._connected_without(b)]
        # 决策量：x = [数据中心功率, 各 gen 有功, 各 gen 电压设定值, 平衡机电压设定值]
        self.nx = 1 + 2 * self.ng + 1
        vs = self.rules["v_set"]
        self.lb = np.r_[0.0, np.zeros(self.ng), np.full(self.ng + 1, vs[0])]
        self.ub = np.r_[np.inf, n.gen.max_p_mw.values, np.full(self.ng + 1, vs[1])]
        self.runs = 0

    @classmethod
    def from_dir(cls, task_dir, bus=None, **rules):
        """从题目目录读入网络和规则，保证与校验器看到的是同一份数据。"""
        import json
        from pathlib import Path
        d = Path(task_dir)
        t = json.loads((d / "task_ac.json").read_text(encoding="utf-8"))
        base = dict(pf=t["pf"], emerg_factor=t["emerg_factor"], v_base=tuple(t["v_base"]), v_cont=tuple(t["v_cont"]), v_set=tuple(t["v_set"]))
        return cls(pp.from_json(str(d / "network.json")), t["bus"] if bus is None else bus, **dict(base, **rules))

    def _connected_without(self, br):
        n = self.net
        g = nx.MultiGraph()
        g.add_nodes_from(n.bus.index)
        for i in n.line.index:
            if br != ("line", i):
                g.add_edge(n.line.from_bus.at[i], n.line.to_bus.at[i])
        for i in n.trafo.index:
            if br != ("trafo", i):
                g.add_edge(n.trafo.hv_bus.at[i], n.trafo.lv_bus.at[i])
        return nx.is_connected(g)

    def x0(self):
        n = self.net
        return np.r_[0.0, n.gen.p_mw.values, n.gen.vm_pu.values, n.ext_grid.vm_pu.values].clip(self.lb, np.where(np.isinf(self.ub), 1e9, self.ub))

    def unpack(self, x):
        n = self.net
        return dict(dc_mw=float(x[0]),
                    p_mw={f"gen_{i}": float(v) for i, v in zip(n.gen.index, x[1:1 + self.ng])},
                    vm_pu={**{f"gen_{i}": float(v) for i, v in zip(n.gen.index, x[1 + self.ng:1 + 2 * self.ng])}, "ext_grid_0": float(x[-1])})

    def pack(self, plan):
        n = self.net
        return np.r_[plan["dc_mw"], [plan["p_mw"][f"gen_{i}"] for i in n.gen.index],
                     [plan["vm_pu"][f"gen_{i}"] for i in n.gen.index], plan["vm_pu"]["ext_grid_0"]]

    def bounds(self, outage):
        """各监视量的上下限，顺序与 evaluate 的输出一致：母线电压、支路视在功率、机组无功、平衡机无功、平衡机有功。"""
        n = self.net
        v = self.rules["v_base"] if outage is None else self.rules["v_cont"]
        lim = self.normal if outage is None else self.emerg
        e = n.ext_grid.iloc[0]
        slack = 1e-3 if self.rules["q_switch"] else 0.0      # 切换模式下机组无功正好停在限值上，留一点数值余量
        lo = np.r_[np.full(len(n.bus), v[0]), np.full(len(lim), -1e5), n.gen.min_q_mvar.values - slack, e.min_q_mvar, e.min_p_mw]
        hi = np.r_[np.full(len(n.bus), v[1]), lim, n.gen.max_q_mvar.values + slack, e.max_q_mvar, e.max_p_mw]
        nb, nl = len(n.bus), len(lim)
        if self.rules["relax_vq"] or self.rules["relax_v"]:
            lo[:nb], hi[:nb] = 0.80, 1.20              # 仍保留一个很宽的数值边界，避免出现明显不合理的电压
        if self.rules["relax_vq"] or self.rules["relax_q"]:
            lo[nb + nl:nb + nl + self.ng + 1], hi[nb + nl:nb + nl + self.ng + 1] = -1e5, 1e5
        return lo, hi

    def labels(self):
        n = self.net
        return ([f"V@bus{b}" for b in n.bus.index] + [f"S@{b}" for b in self.names] + [f"Q@gen_{i}" for i in n.gen.index]
                + ["Q@ext_grid_0", "P@ext_grid_0"])

    def evaluate(self, x, outage):
        """在给定方案和停运情形下做一次交流潮流，返回监视量；不收敛返回 None。"""
        n = self.net
        n.load.at[self.dc, "p_mw"] = x[0]
        n.load.at[self.dc, "q_mvar"] = x[0] * self.tanphi
        n.gen["p_mw"] = x[1:1 + self.ng]
        n.gen["vm_pu"] = x[1 + self.ng:1 + 2 * self.ng]
        n.ext_grid["vm_pu"] = x[-1]
        if outage is not None:
            n[outage[0]].at[outage[1], "in_service"] = False
        try:
            ok = False
            for kw in (dict(init="dc"), dict(init="flat"), dict(init="dc", algorithm="iwamoto_nr")):
                try:
                    self.runs += 1
                    with contextlib.redirect_stdout(io.StringIO()):          # 某些潮流算法会往屏幕上打印迭代信息，这里不要
                        pp.runpp(n, enforce_q_lims=self.rules["q_switch"], max_iteration=40, **kw)
                    ok = True
                    break
                except Exception:
                    continue
            if not ok:
                return None
            sl = np.maximum(np.hypot(n.res_line.p_from_mw, n.res_line.q_from_mvar), np.hypot(n.res_line.p_to_mw, n.res_line.q_to_mvar)).values
            st = np.maximum(np.hypot(n.res_trafo.p_hv_mw, n.res_trafo.q_hv_mvar), np.hypot(n.res_trafo.p_lv_mw, n.res_trafo.q_lv_mvar)).values
            s = np.r_[sl, st]
            if outage is not None:
                s[self.branches.index(outage)] = 0.0      # 只有明确停运的这条支路按零处理
            e = n.res_ext_grid.iloc[0]
            y = np.r_[n.res_bus.vm_pu.values, s, n.res_gen.q_mvar.values, e.q_mvar, e.p_mw]
            return y if np.isfinite(y).all() else None    # 其余任何量不是有限数值，都当作没有得到有效结果
        finally:
            if outage is not None:
                n[outage[0]].at[outage[1], "in_service"] = True

    def violations(self, x, tol=None):
        """逐情形检查。返回 (最大相对越限, 明细列表, 不收敛的情形)。越限用各量的量纲归一：电压按 0.01，功率按 1。"""
        scale = self._scale()
        worst, detail, failed = -np.inf, [], []
        lab = self.labels()
        for o in self.outages:
            y = self.evaluate(x, o)
            if y is None:
                failed.append(o)
                continue
            lo, hi = self.bounds(o)
            v = np.maximum(lo - y, y - hi) / scale
            for k in np.where(v > 1e-9)[0]:
                detail.append((None if o is None else f"{o[0]}_{o[1]}", lab[k], float(y[k]), float(lo[k]), float(hi[k]), float(v[k])))
            worst = max(worst, float(v.max()))
        return worst, sorted(detail, key=lambda d: -d[-1]), failed

    def _scale(self):
        n = self.net
        return np.r_[np.full(len(n.bus), 0.01), np.ones(len(self.names)), np.ones(self.ng), 1.0, 1.0]

    # ---------- 逐次线性规划 ----------
    def _lin_one(self, x, o, hP=1.0, hV=0.002):
        y0 = self.evaluate(x, o)
        if y0 is None:
            return None
        Jo = np.zeros((len(y0), self.nx))
        for k in range(self.nx):
            h = hV if k > self.ng else hP
            xp = x.copy()
            xp[k] += h
            yk = self.evaluate(xp, o)
            if yk is None:
                return None
            Jo[:, k] = (yk - y0) / h
        return y0, Jo

    def linearize(self, x, states, hP=1.0, hV=0.002):
        """对每个情形求监视量及其对决策量的有限差分灵敏度。self.workers > 1 时各情形分给多个进程算。"""
        workers = getattr(self, "workers", 1)
        if workers > 1 and len(states) > 1:
            global _POOL_MODEL
            if getattr(self, "_pool", None) is None:
                import multiprocessing as mp
                _POOL_MODEL = self
                self._pool = mp.get_context("fork").Pool(workers)
            res = self._pool.map(_lin_state, [(x, o, hP, hV) for o in states])
        else:
            res = [self._lin_one(x, o, hP, hV) for o in states]
        if any(r is None for r in res):
            return None
        return [r[0] for r in res], [r[1] for r in res]

    def slp(self, x=None, iters=40, radius=(60.0, 0.02), log=print, states=None, margin=0.10, accept=-0.02, fix_dc=None):
        """margin：线性规划里把每条限额收紧的量（归一化单位：电压 0.01 标幺、功率 1 MVA）。
        accept：新点的最坏越限（有符号）不超过这个值才算可行，负数表示必须留有余量。
        fix_dc：给定时把数据中心功率固定在该值，只求一份合规方案。"""
        """最大化数据中心功率。先恢复可行性（弹性变量带重罚），可行后逐步推高功率。"""
        x = self.x0() if x is None else np.array(x, float)
        states = self.outages if states is None else states
        scale = self._scale()
        rP, rV = radius
        best = None
        for it in range(iters):
            lin = self.linearize(x, states)
            if lin is None:
                rP, rV = rP / 2, rV / 2
                log(f"  第 {it} 轮：线性化时潮流不收敛，缩小步长")
                if best is not None:
                    x = best[0].copy()
                continue
            Y, J = lin
            A, b = [], []
            for o, y, Jo in zip(states, Y, J):
                lo, hi = self.bounds(o)
                keep_hi = (hi - y) / scale < 80        # 离边界很远的约束不必进入线性规划
                keep_lo = (y - lo) / scale < 80
                A += [Jo[keep_hi] / scale[keep_hi, None], -Jo[keep_lo] / scale[keep_lo, None]]
                b += [(hi - y)[keep_hi] / scale[keep_hi] - margin, (y - lo)[keep_lo] / scale[keep_lo] - margin]
            A, b = np.vstack(A), np.concatenate(b)
            m = len(b)
            viol_now = float(-b.min() - margin)
            # 变量：步长 d（nx 个）、一个公共的弹性变量 s ≥ 0
            c = np.r_[0.0 if fix_dc is not None else -1.0, np.zeros(self.nx - 1), 1e4]
            A_ub = np.hstack([A, -np.ones((m, 1))])
            step = np.r_[rP, np.full(self.ng, rP), np.full(self.ng + 1, rV)]
            lbd = np.maximum(self.lb - x, -step)
            ubd = np.minimum(np.where(np.isinf(self.ub), 1e9, self.ub) - x, step)
            if fix_dc is not None:
                lbd[0] = ubd[0] = fix_dc - x[0]
            res = linprog(c, A_ub=A_ub, b_ub=b, bounds=[(l, u) for l, u in zip(lbd, ubd)] + [((-2.0 if fix_dc is not None else 0.0), None)], method="highs")
            if res.status != 0:
                log(f"  第 {it} 轮：线性规划求解失败（状态 {res.status}）")
                break
            xn = x + res.x[:self.nx]
            worst, detail, failed = self.violations(xn)
            ok = (not failed) and worst <= accept        # 参考解要求严格落在限额之内并留有余量，不借用校验容差
            log(f"  第 {it:2d} 轮：数据中心 {xn[0]:8.2f} MW，线性化前越限 {viol_now:7.3f}，新点实际越限 {worst:7.3f}"
                f"{'，不收敛 ' + str(len(failed)) if failed else ''}，步长 {rP:.1f}/{rV:.4f}{'  可行' if ok else ''}")
            if ok and fix_dc is not None:
                return (xn.copy(), worst), xn
            if ok and (best is None or xn[0] > best[0][0] + 1e-6):
                gain = xn[0] - (best[0][0] if best is not None else -np.inf)
                best = (xn.copy(), worst)
                x = xn
                rP, rV = min(rP * 1.5, 200.0), min(rV * 1.5, 0.05)
                if gain < 0.01:
                    break
            elif best is None and not failed and worst < viol_now * 0.95 + 1e-9:
                x = xn                                   # 还不可行，但越限在减小，接受
            elif best is None and not failed:
                x = xn
                rP, rV = rP * 0.7, rV * 0.7
            else:
                rP, rV = rP / 2, rV / 2
                if best is not None:
                    x = best[0].copy()
                if rP < 0.02:
                    break
        return best, x

    # ---------- 第二种办法：序列二次规划（SLSQP），与逐次线性规划互相印证 ----------
    def sqp(self, x=None, maxiter=40, margin=0.10, log=print):
        """用 scipy 的 SLSQP 直接解带全部约束的非线性规划，梯度由有限差分给出。
        结束后用逐次线性规划在原地做一次可行性恢复（必要时略减数据中心功率），保证返回的方案严格合规。"""
        from scipy.optimize import minimize
        x = self.x0() if x is None else np.array(x, float)
        sc = np.r_[100.0, np.full(self.ng, 100.0), np.full(self.ng + 1, 0.1)]      # 变量换算：功率以 100 MW、电压以 0.1 标幺为单位
        scale = self._scale()
        cache = {}

        def cons(z):
            key = z.tobytes()
            if key not in cache:
                xx, out = z * sc, []
                for o in self.outages:
                    y = self.evaluate(xx, o)
                    lo, hi = self.bounds(o)
                    if y is None:
                        out.append(np.full(2 * len(lo), -50.0))
                    else:
                        out.append(np.r_[(hi - y) / scale - margin, (y - lo) / scale - margin].clip(-1e3, 200.0))
                cache.clear()
                cache[key] = np.concatenate(out)
            return cache[key]

        def jac(z):
            lin = self.linearize(z * sc, self.outages)
            if lin is None:
                return np.zeros((len(cons(z)), self.nx))
            rows = []
            for o, Jo in zip(self.outages, lin[1]):
                J = Jo / scale[:, None] * sc[None, :]
                rows += [-J, J]
            g = np.vstack(rows)
            g[cons(z) >= 199.999] = 0.0            # 被截断的远离边界的约束，梯度记为零
            return g

        it = [0]

        def cb(z):
            it[0] += 1
            log(f"  SQP 第 {it[0]:2d} 步：数据中心 {z[0] * sc[0]:8.2f} MW，最小余量 {cons(z).min():8.3f}")

        ub = np.where(np.isinf(self.ub), 2000.0, self.ub)
        res = minimize(lambda z: -z[0], x / sc, jac=lambda z: np.r_[-1.0, np.zeros(self.nx - 1)], method="SLSQP",
                       bounds=list(zip(self.lb / sc, ub / sc)), constraints=[dict(type="ineq", fun=cons, jac=jac)],
                       callback=cb, options=dict(maxiter=maxiter, ftol=1e-7))
        xs = (res.x * sc).clip(self.lb, ub)
        log(f"  SQP 结束：{res.message}；数据中心 {xs[0]:.3f} MW，开始可行性恢复")
        for back in (0.0, 0.1, 0.3, 1.0, 3.0, 10.0):
            best, _ = self.slp(xs, iters=8, radius=(5.0, 0.005), log=lambda s: None, fix_dc=max(0.0, xs[0] - back))
            if best is not None:
                return best, str(res.message)
        return None, str(res.message)
