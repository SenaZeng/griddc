"""交流题的独立校验器：只检查，不求解。

与参考解程序（acopt.py）不共用任何代码。输入是题目目录里的数据文件和一份运行方案：
    {"dc_mw": 数值, "p_mw": {"gen_0": 数值, ...}, "vm_pu": {"gen_0": 数值, ..., "ext_grid_0": 数值}}
对基态和每个不解列的单支路停运情形，各从原始网络的一份新副本出发做交流潮流，逐项检查：
    母线电压、支路两端视在功率、各机组无功、平衡机有功和无功。
规则：
- 平衡机承担功率差额；其余机组有功和全部电压设定值在各情形下不变。
- 潮流不做无功到限切换（enforce_q_lims=False）；无功超限即不合规。
- 潮流不收敛时按固定的四种"算法 + 初值"依次尝试；都不收敛记为"无法验证"，不通过，但与确认的越限分开统计。
"""
import contextlib
import copy
import io
import json
import math
import warnings
from pathlib import Path

import networkx as nx
import numpy as np
import pandas as pd
import pandapower as pp

warnings.filterwarnings("ignore")

ATTEMPTS = (dict(algorithm="nr", init="dc"), dict(algorithm="nr", init="flat"),
            dict(algorithm="iwamoto_nr", init="dc"), dict(algorithm="iwamoto_nr", init="flat"))


def _num(x, name):
    if isinstance(x, bool) or not isinstance(x, (int, float)) or not math.isfinite(x):
        return None, f"{name} 不是有限的数值"
    return float(x), None


class ACVerifier:
    def __init__(self, task_dir):
        d = Path(task_dir)
        self.net = pp.from_json(str(d / "network.json"))
        self.task = json.loads((d / "task_ac.json").read_text(encoding="utf-8"))
        self.limits = pd.read_csv(d / "limits_ac.csv").set_index("branch_id")
        self.units = pd.read_csv(d / "generators_ac.csv").set_index("unit_id")
        self.tol = self.task["tol"]
        self.tanphi = math.tan(math.acos(self.task["pf"]))
        self.pv = [u for u in self.units.index if self.units.at[u, "role"] == "voltage_controlled"]
        self.slack = [u for u in self.units.index if self.units.at[u, "role"] == "balancing"][0]
        self.outages = [None] + [b for b in self.limits.index if self._connected_without(b)]

    def _connected_without(self, branch):
        g = nx.MultiGraph()
        g.add_nodes_from(self.net.bus.index)
        for b, r in self.limits.iterrows():
            if b != branch:
                g.add_edge(int(r.from_bus), int(r.to_bus))
        return nx.is_connected(g)

    # ---------- 输入检查 ----------
    def check_input(self, plan):
        errs = []
        if not isinstance(plan, dict):
            return ["方案不是 JSON 对象"]
        dc, e = _num(plan.get("dc_mw"), "dc_mw")
        if e:
            errs.append(e)
        elif dc < 0:
            errs.append("dc_mw 为负")
        p, v = plan.get("p_mw"), plan.get("vm_pu")
        if not isinstance(p, dict) or not isinstance(v, dict):
            return errs + ["缺少 p_mw 或 vm_pu"]
        if set(p) != set(self.pv):
            errs.append(f"p_mw 应当恰好包含这些机组：{sorted(self.pv)}")
        if set(v) != set(self.pv) | {self.slack}:
            errs.append(f"vm_pu 应当恰好包含这些机组：{sorted(self.pv) + [self.slack]}")
        lo, hi = self.task["v_set"]
        for u in self.pv:
            if u in p:
                x, e = _num(p[u], f"p_mw[{u}]")
                if e:
                    errs.append(e)
                elif not (self.units.at[u, "p_min_mw"] - self.tol["p_mw"] <= x <= self.units.at[u, "p_max_mw"] + self.tol["p_mw"]):
                    errs.append(f"{u} 的有功 {x:g} 超出 {self.units.at[u, 'p_min_mw']:g} 到 {self.units.at[u, 'p_max_mw']:g}")
        for u in self.pv + [self.slack]:
            if u in v:
                x, e = _num(v[u], f"vm_pu[{u}]")
                if e:
                    errs.append(e)
                elif not (lo - self.tol["v_pu"] <= x <= hi + self.tol["v_pu"]):
                    errs.append(f"{u} 的电压设定值 {x:g} 超出 {lo} 到 {hi}")
        return errs

    # ---------- 单个情形 ----------
    def _state(self, plan, outage, mode="full"):
        n = copy.deepcopy(self.net)                       # 每个情形都从原始网络的新副本出发
        pp.create_load(n, self.task["bus"], p_mw=plan["dc_mw"], q_mvar=plan["dc_mw"] * self.tanphi)
        for u in self.pv:
            i = int(u.split("_")[1])
            n.gen.at[i, "p_mw"] = plan["p_mw"][u]
            n.gen.at[i, "vm_pu"] = plan["vm_pu"][u]
        n.ext_grid.at[n.ext_grid.index[0], "vm_pu"] = plan["vm_pu"][self.slack]
        if outage is not None:
            tab, i = outage.rsplit("_", 1)
            n[tab].at[int(i), "in_service"] = False
        for kw in ATTEMPTS:
            try:
                with contextlib.redirect_stdout(io.StringIO()):          # 某些潮流算法会往屏幕上打印迭代信息，这里不要
                    pp.runpp(n, enforce_q_lims=False, distributed_slack=False, voltage_depend_loads=False,
                             calculate_voltage_angles=True, run_control=False, max_iteration=50, **kw)
                break
            except Exception:
                n = n  # 换下一种组合再试
        else:
            return None
        if n.res_bus.vm_pu.isna().any() or len(n.res_load) != len(n.load) or n.res_load.p_mw.isna().any():
            return None                                   # 有母线或负荷被排除在计算之外，不算得到了有效结果
        # 全部关键结果必须是有限数值；只有明确停运的那条支路不查。否则 NaN 与上下限比较恒为假，会漏过越限。
        vals = [n.res_bus.vm_pu.values, n.res_gen.q_mvar.values, n.res_gen.p_mw.values, n.res_ext_grid[["p_mw", "q_mvar"]].values.ravel(),
                n.res_load.p_mw.values, n.res_load.q_mvar.values]
        if len(n.res_gen) != len(n.gen) or len(n.res_bus) != len(n.bus):
            return None                                   # 有机组或母线没有结果
        dc = n.res_load.iloc[-1]                          # 数据中心是最后加入的那个负荷：必须按指定的有功和无功参与了计算
        if abs(dc.p_mw - plan["dc_mw"]) > 1e-6 or abs(dc.q_mvar - plan["dc_mw"] * self.tanphi) > 1e-6:
            return None
        for u in self.pv:                                 # 非平衡机组的实际有功必须等于提交的数值
            if abs(float(n.res_gen.p_mw.at[int(u.split("_")[1])]) - plan["p_mw"][u]) > 1e-6:
                return None
        for b in self.limits.index:
            if b != outage:
                tab, i = b.rsplit("_", 1)
                cols = ["p_from_mw", "q_from_mvar", "p_to_mw", "q_to_mvar"] if tab == "line" else ["p_hv_mw", "q_hv_mvar", "p_lv_mw", "q_lv_mvar"]
                vals.append(n["res_" + tab].loc[int(i), cols].values.astype(float))
        if not all(np.isfinite(np.asarray(x, float)).all() for x in vals):
            return None
        if getattr(self, "_keep", None) is not None:      # 供两套校验器逐项比对用
            br = {}
            for b in self.limits.index:
                if b != outage:
                    tab, i = b.rsplit("_", 1)
                    res = n["res_" + tab].loc[int(i)]
                    ends = (("p_from_mw", "q_from_mvar"), ("p_to_mw", "q_to_mvar")) if tab == "line" else (("p_hv_mw", "q_hv_mvar"), ("p_lv_mw", "q_lv_mvar"))
                    br[b] = tuple(float(math.hypot(res[a], res[c])) for a, c in ends)
            e0 = n.res_ext_grid.iloc[0]
            self._keep[outage or "base"] = dict(vm={f"bus_{b}": float(v) for b, v in n.res_bus.vm_pu.items()},
                                               unit_q={u: float(n.res_gen.q_mvar.at[int(u.split("_")[1])]) for u in self.pv},
                                               slack_q=float(e0.q_mvar), slack_p=float(e0.p_mw), branch=br)
        out, tol = [], self.tol
        relax_v, relax_q = mode in ("relaxed_vq", "relaxed_v"), mode in ("relaxed_vq", "relaxed_q")
        vlo, vhi = (0.80, 1.20) if relax_v else (self.task["v_base"] if outage is None else self.task["v_cont"])
        for b, vm in n.res_bus.vm_pu.items():
            if vm < vlo - tol["v_pu"] or vm > vhi + tol["v_pu"]:
                out.append(("voltage", f"bus_{b}", float(vm), vlo, vhi))
        col = "normal_mva" if outage is None else "emergency_mva"
        for b, r in self.limits.iterrows():
            if b == outage:
                continue
            tab, i = b.rsplit("_", 1)
            res = n["res_" + tab].loc[int(i)]
            ends = (("p_from_mw", "q_from_mvar"), ("p_to_mw", "q_to_mvar")) if tab == "line" else (("p_hv_mw", "q_hv_mvar"), ("p_lv_mw", "q_lv_mvar"))
            s = max(math.hypot(res[a], res[c]) for a, c in ends)
            if s > r[col] * (1 + tol["s_rel"]):
                out.append(("branch", b, float(s), 0.0, float(r[col])))
        for u in ([] if relax_q else self.pv):
            q = float(n.res_gen.q_mvar.at[int(u.split("_")[1])])
            if q < self.units.at[u, "q_min_mvar"] - tol["q_mvar"] or q > self.units.at[u, "q_max_mvar"] + tol["q_mvar"]:
                out.append(("unit_q", u, q, float(self.units.at[u, "q_min_mvar"]), float(self.units.at[u, "q_max_mvar"])))
        e, s = n.res_ext_grid.iloc[0], self.units.loc[self.slack]
        if (not relax_q) and (e.q_mvar < s.q_min_mvar - tol["q_mvar"] or e.q_mvar > s.q_max_mvar + tol["q_mvar"]):
            out.append(("slack_q", self.slack, float(e.q_mvar), float(s.q_min_mvar), float(s.q_max_mvar)))
        if e.p_mw < s.p_min_mw - tol["p_mw"] or e.p_mw > s.p_max_mw + tol["p_mw"]:
            out.append(("slack_p", self.slack, float(e.p_mw), float(s.p_min_mw), float(s.p_max_mw)))
        return out

    # ---------- 整份方案 ----------
    def verify(self, plan, mode: str = "full", keep: bool = False, full_list: bool = False) -> dict:
        """mode="full" 是正式判分用的完整规则。其余三种只用于开发阶段的对照计算：
        relaxed_vq 放开母线电压和机组无功的运行限额；relaxed_v、relaxed_q 只放开其中一类。
        无论哪种模式，支路视在功率、平衡机有功、各机组有功、电压设定值范围、潮流收敛和结果完整性都照查。"""
        if mode not in ("full", "relaxed_vq", "relaxed_v", "relaxed_q"):
            raise ValueError(mode)
        errs = self.check_input(plan)
        if errs:
            return dict(status="bad_input", feasible=False, errors=errs)
        viol, unverified = [], []
        self._keep = {} if keep else None
        for o in self.outages:
            r = self._state(plan, o, mode)
            if r is None:
                unverified.append(o or "base")
            else:
                viol += [dict(state=o or "base", kind=k, where=w, value=round(v, 5), low=lo, high=hi) for k, w, v, lo, hi in r]
        status = "violation" if viol else ("unverified" if unverified else "feasible")
        kinds = sorted({v["kind"] for v in viol})
        out = dict(status=status, mode=mode, feasible=status == "feasible", states=len(self.outages), violations=viol if full_list else viol[:30],
                   n_violations=len(viol), violation_kinds=kinds, unverified=unverified, dc_mw=float(plan["dc_mw"]))
        if keep:
            out["quantities"], self._keep = self._keep, None
        return out
