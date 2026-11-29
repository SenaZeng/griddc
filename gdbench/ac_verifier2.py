"""交流题的第二套校验器：由元件参数自行建立导纳矩阵、自行求解潮流。

与第一套校验器（ac_verifier.py，调用 pandapower 的潮流）和参考解程序（acopt.py、acnlp.py）都不共用物理计算代码：
- 只用 pandapower 读入 network.json 里的元件表，不调用它的潮流函数和导纳矩阵函数；
- 线路的 π 型等值、变压器的变比和短路阻抗、标幺化、节点编号、停运支路，全部在本文件里处理；
- 牛顿法潮流在本文件里另写一份。
检查的规则与第一套相同：母线电压、支路两端视在功率、各机组无功、平衡机有功和无功；容差取自题目文件。
方案格式的检查（字段是否齐全、是否为有限数值、是否在机组范围内）不属于物理计算，沿用第一套的 check_input。
"""
import json
import math
from pathlib import Path

import numpy as np
import pandas as pd
import pandapower as pp


class ACVerifier2:
    def __init__(self, task_dir):
        d = Path(task_dir)
        n = pp.from_json(str(d / "network.json"))
        self.task = json.loads((d / "task_ac.json").read_text(encoding="utf-8"))
        self.limits = pd.read_csv(d / "limits_ac.csv").set_index("branch_id")
        self.units = pd.read_csv(d / "generators_ac.csv").set_index("unit_id")
        self.tol = self.task["tol"]
        self.tanphi = math.tan(math.acos(self.task["pf"]))
        for tab in ("shunt", "sgen", "ward", "xward", "impedance", "trafo3w", "switch", "storage", "dcline"):
            if tab in n and len(n[tab]):
                raise NotImplementedError(f"第二套校验器不支持元件 {tab}")
        if not (n.bus.in_service.all() and n.line.in_service.all() and n.trafo.in_service.all() and n.load.in_service.all()
                and n.gen.in_service.all() and len(n.ext_grid) == 1):
            raise NotImplementedError("第二套校验器要求全部元件在运行，且只有一个平衡机")
        def _all(df, col, value):                        # 列不存在或为空值按默认处理
            return col not in df.columns or all((v != v) or abs(float(v) - value) < 1e-12 for v in df[col])
        if not all(_all(n.load, c, 0.0) for c in ("const_z_p_percent", "const_z_q_percent", "const_i_p_percent", "const_i_q_percent", "const_z_percent", "const_i_percent")):
            raise NotImplementedError("第二套校验器只支持恒功率负荷")
        if not (_all(n.gen, "scaling", 1.0) and _all(n.line, "df", 1.0) and _all(n.trafo, "df", 1.0) and _all(n.trafo, "shift_degree", 0.0)
                and _all(n.trafo, "tap_step_degree", 0.0) and _all(n.ext_grid, "va_degree", 0.0)):
            raise NotImplementedError("第二套校验器不支持：机组出力缩放、线路或变压器降额系数、移相、平衡机相角不为零")
        self.sbase, self.fhz = float(n.sn_mva), float(n.f_hz)
        self.buses = [int(b) for b in n.bus.index]
        self.pos = {b: k for k, b in enumerate(self.buses)}
        self.nb = len(self.buses)
        vn = {int(b): float(v) for b, v in n.bus.vn_kv.items()}
        # ---- 支路：按 limits_ac.csv 的编号，逐条算出 (首端, 末端, 串联导纳, 首端并联导纳, 末端并联导纳, 变比) ----
        self.branch = {}
        for i, r in n.line.iterrows():
            zb = vn[int(r.from_bus)] ** 2 / self.sbase
            par = float(r.parallel)
            z = complex(r.r_ohm_per_km, r.x_ohm_per_km) * r.length_km / par / zb
            ysh = complex(r.g_us_per_km * 1e-6, 2 * math.pi * self.fhz * r.c_nf_per_km * 1e-9) * r.length_km * par * zb
            self.branch[f"line_{i}"] = (self.pos[int(r.from_bus)], self.pos[int(r.to_bus)], 1 / z, ysh / 2, ysh / 2, 1.0 + 0j)
        for i, r in n.trafo.iterrows():
            if abs(float(r.i0_percent)) > 0 or abs(float(r.pfe_kw)) > 0:
                raise NotImplementedError("第二套校验器不支持有励磁支路的变压器")
            kind = str(r.get("tap_changer_type", "Ratio"))
            if kind not in ("Ratio", "None", "nan"):
                raise NotImplementedError(f"第二套校验器不支持分接头类型 {kind}")
            step = 0.0 if pd.isna(r.tap_step_percent) or pd.isna(r.tap_pos) else (float(r.tap_pos) - float(r.tap_neutral)) * float(r.tap_step_percent) / 100.0
            vh, vl = float(r.vn_hv_kv), float(r.vn_lv_kv)
            if str(r.tap_side) == "lv":
                vl *= 1 + step
            else:
                vh *= 1 + step
            ratio = (vh / vn[int(r.hv_bus)]) / (vl / vn[int(r.lv_bus)])
            shift = math.radians(float(r.shift_degree) if not pd.isna(r.shift_degree) else 0.0)
            par = float(r.parallel)
            k = self.sbase / float(r.sn_mva) * (float(r.vn_lv_kv) / vn[int(r.lv_bus)]) ** 2
            zk, rk = float(r.vk_percent) / 100 * k, float(r.vkr_percent) / 100 * k
            z = complex(rk, math.sqrt(max(zk * zk - rk * rk, 0.0))) / par
            self.branch[f"trafo_{i}"] = (self.pos[int(r.hv_bus)], self.pos[int(r.lv_bus)], 1 / z, 0j, 0j, ratio * complex(math.cos(shift), math.sin(shift)))
        if list(self.branch) != list(self.limits.index):
            raise ValueError("limits_ac.csv 的支路与网络不一致")
        # ---- 负荷、机组 ----
        self.Pl, self.Ql = np.zeros(self.nb), np.zeros(self.nb)
        for _, r in n.load.iterrows():
            self.Pl[self.pos[int(r.bus)]] += float(r.p_mw) * float(r.scaling)
            self.Ql[self.pos[int(r.bus)]] += float(r.q_mvar) * float(r.scaling)
        self.pv = [u for u in self.units.index if self.units.at[u, "role"] == "voltage_controlled"]
        self.slack_unit = [u for u in self.units.index if self.units.at[u, "role"] == "balancing"][0]
        self.unit_bus = {u: self.pos[int(self.units.at[u, "bus"])] for u in self.units.index}
        if len(set(self.unit_bus.values())) != len(self.unit_bus):
            raise NotImplementedError("第二套校验器要求每条发电母线只有一台机组")
        self.dcbus = self.pos[int(self.task["bus"])]
        self.outages = [None] + [b for b in self.branch if self._connected_without(b)]

    def _connected_without(self, out):
        adj = {k: set() for k in range(self.nb)}
        for b, (f, t, *_rest) in self.branch.items():
            if b != out:
                adj[f].add(t)
                adj[t].add(f)
        seen, todo = {0}, [0]
        while todo:
            for j in adj[todo.pop()]:
                if j not in seen:
                    seen.add(j)
                    todo.append(j)
        return len(seen) == self.nb

    def _ybus(self, out):
        Y = np.zeros((self.nb, self.nb), complex)
        for b, (f, t, ys, yf, yt, tap) in self.branch.items():
            if b == out:
                continue
            Y[f, f] += (ys + yf) / (tap * np.conj(tap))
            Y[f, t] += -ys / np.conj(tap)
            Y[t, f] += -ys / tap
            Y[t, t] += ys + yt
        return Y

    def _flows(self, V, out):
        res = {}
        for b, (f, t, ys, yf, yt, tap) in self.branch.items():
            if b == out:
                continue
            i_f = (ys + yf) / (tap * np.conj(tap)) * V[f] - ys / np.conj(tap) * V[t]
            i_t = -ys / tap * V[f] + (ys + yt) * V[t]
            res[b] = (abs(V[f] * np.conj(i_f)) * self.sbase, abs(V[t] * np.conj(i_t)) * self.sbase)
        return res

    def _powerflow(self, plan, out):
        Y = self._ybus(out)
        P, Q = -self.Pl.copy(), -self.Ql.copy()
        P[self.dcbus] -= plan["dc_mw"]
        Q[self.dcbus] -= plan["dc_mw"] * self.tanphi
        for u in self.pv:
            P[self.unit_bus[u]] += plan["p_mw"][u]
        P, Q = P / self.sbase, Q / self.sbase
        sl = self.unit_bus[self.slack_unit]
        setb = {self.unit_bus[u]: plan["vm_pu"][u] for u in self.pv + [self.slack_unit]}
        pq = np.array([k for k in range(self.nb) if k not in setb])
        ns = np.array([k for k in range(self.nb) if k != sl])
        for damp in (1.0, 0.5):                                # 先用完整步长；不收敛再用减半步长重来
            vm, va = np.ones(self.nb), np.zeros(self.nb)
            for k, v in setb.items():
                vm[k] = v
            for _ in range(80):
                V = vm * np.exp(1j * va)
                I = Y @ V
                S = V * np.conj(I)
                F = np.r_[S.real[ns] - P[ns], S.imag[pq] - Q[pq]]
                if not np.isfinite(F).all():
                    break
                if np.abs(F).max() < 1e-11:
                    if vm.min() < 0.3:
                        break
                    return V, S, Y
                dSa = 1j * np.diag(V) @ np.conj(np.diag(I) - Y @ np.diag(V))
                dSm = np.diag(V) @ np.conj(Y @ np.diag(V / vm)) + np.diag(np.conj(I) * V / vm)
                J = np.block([[dSa.real[np.ix_(ns, ns)], dSm.real[np.ix_(ns, pq)]], [dSa.imag[np.ix_(pq, ns)], dSm.imag[np.ix_(pq, pq)]]])
                try:
                    dx = np.linalg.solve(J, -F)
                except np.linalg.LinAlgError:
                    break
                va[ns] += damp * dx[:len(ns)]
                vm[pq] += damp * dx[len(ns):]
        return None

    def state(self, plan, out):
        """一个情形下的各监视量；潮流不收敛返回 None。"""
        r = self._powerflow(plan, out)
        if r is None:
            return None
        V, S, _ = r
        q = {}
        for u in self.pv + [self.slack_unit]:
            k = self.unit_bus[u]
            q[u] = S.imag[k] * self.sbase + self.Ql[k] + (plan["dc_mw"] * self.tanphi if k == self.dcbus else 0.0)
        ks = self.unit_bus[self.slack_unit]
        p_slack = S.real[ks] * self.sbase + self.Pl[ks] + (plan["dc_mw"] if ks == self.dcbus else 0.0)
        out_q = dict(vm={f"bus_{b}": float(abs(V[self.pos[b]])) for b in self.buses}, unit_q={u: float(q[u]) for u in self.pv},
                     slack_q=float(q[self.slack_unit]), slack_p=float(p_slack), branch={b: (float(a), float(c)) for b, (a, c) in self._flows(V, out).items()})
        vals = list(out_q["vm"].values()) + list(out_q["unit_q"].values()) + [out_q["slack_q"], out_q["slack_p"]] + [x for ab in out_q["branch"].values() for x in ab]
        return out_q if all(math.isfinite(x) for x in vals) else None

    def check(self, q, out, mode="full"):
        tol, viol = self.tol, []
        relax_v, relax_q = mode in ("relaxed_vq", "relaxed_v"), mode in ("relaxed_vq", "relaxed_q")
        vlo, vhi = (0.80, 1.20) if relax_v else (self.task["v_base"] if out is None else self.task["v_cont"])
        for b, vm in q["vm"].items():
            if vm < vlo - tol["v_pu"] or vm > vhi + tol["v_pu"]:
                viol.append(("voltage", b, vm, vlo, vhi))
        col = "normal_mva" if out is None else "emergency_mva"
        for b, (sf, st) in q["branch"].items():
            lim = float(self.limits.at[b, col])
            if max(sf, st) > lim * (1 + tol["s_rel"]):
                viol.append(("branch", b, max(sf, st), 0.0, lim))
        if not relax_q:
            for u, v in q["unit_q"].items():
                lo, hi = float(self.units.at[u, "q_min_mvar"]), float(self.units.at[u, "q_max_mvar"])
                if v < lo - tol["q_mvar"] or v > hi + tol["q_mvar"]:
                    viol.append(("unit_q", u, v, lo, hi))
            lo, hi = float(self.units.at[self.slack_unit, "q_min_mvar"]), float(self.units.at[self.slack_unit, "q_max_mvar"])
            if q["slack_q"] < lo - tol["q_mvar"] or q["slack_q"] > hi + tol["q_mvar"]:
                viol.append(("slack_q", self.slack_unit, q["slack_q"], lo, hi))
        lo, hi = float(self.units.at[self.slack_unit, "p_min_mw"]), float(self.units.at[self.slack_unit, "p_max_mw"])
        if q["slack_p"] < lo - tol["p_mw"] or q["slack_p"] > hi + tol["p_mw"]:
            viol.append(("slack_p", self.slack_unit, q["slack_p"], lo, hi))
        return viol

    def verify(self, plan, mode="full", keep=False):
        """plan 须已通过格式检查。返回每个情形的越限清单；keep=True 时同时返回各监视量。"""
        viol, unverified, quantities = [], [], {}
        for o in self.outages:
            q = self.state(plan, o)
            if q is None:
                unverified.append(o or "base")
                continue
            if keep:
                quantities[o or "base"] = q
            viol += [dict(state=o or "base", kind=k, where=w, value=float(v), low=lo, high=hi) for k, w, v, lo, hi in self.check(q, o, mode)]
        status = "violation" if viol else ("unverified" if unverified else "feasible")
        out = dict(status=status, mode=mode, feasible=status == "feasible", states=len(self.outages), violations=viol, n_violations=len(viol),
                   violation_kinds=sorted({v["kind"] for v in viol}), unverified=unverified)
        if keep:
            out["quantities"] = quantities
        return out
