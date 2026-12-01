"""文档 21 的离线对照：直流规则 A（DC-A）、直流规则 B（DC-B）、辅助量 DC-N0，以及直流方案在交流规则下的两个问题。

DC-B 和 DC-N0 直接调用 ac_dc_capacity.py（文档 13 的对照 A 用的同一个线性规划）。本文件新增：
  dc_a           规则 A 的可行范围：各支路有功是数据中心功率的一次函数，逐条约束求区间再取交集，不用优化求解器
  independent    第二条独立路径：自建导纳矩阵，每个停运重新解一次直流潮流，不用分布因子；DC-B、DC-N0 用带相角变量的线性规划
  completions    问题二：直流方案补全电压设定值（甲：原始算例的设定值；乙：冻结的交流参考方案的设定值）后交两套校验器判定
  fixed_capacity 问题三：数据中心功率固定在直流容量上，重新求交流调度，六个初值各解一次，找到即停

不调用任何模型，不参与判分。
"""
import json
from pathlib import Path

import networkx as nx
import numpy as np
import pandapower as pp
import pandas as pd
from pandapower.pypower.idx_brch import BR_X, F_BUS, T_BUS, TAP
from pandapower.pypower.makePTDF import makePTDF
from scipy.optimize import linprog

from . import ac_oracle as O
from .ac_dc_capacity import dc_n1_solution

TOL = 0.01                      # 包含关系检查和两条路径对照允许的数值误差（MW）
BIND = 0.01                     # 起作用的约束：距限额不超过这个数（MW）
HOLD = 1e-6                     # 问题三：求解器返回的容量与指定容量之差不超过这个数（MW）才算固定住了
Q3_STARTS = O.STARTS + ("reference",)


def _read(task_dir, bus=None):
    d = Path(task_dir)
    net = pp.from_json(str(d / "network.json"))
    task = json.loads((d / "task_ac.json").read_text(encoding="utf-8"))
    lim = pd.read_csv(d / "limits_ac.csv")
    pp.rundcpp(net)
    ppc, lk = net._ppc, net._pd2ppc_lookups["bus"]
    br, nb = ppc["branch"], ppc["bus"].shape[0]
    slack = int(lk[net.ext_grid.bus.iloc[0]])
    gb = np.r_[[int(lk[b]) for b in net.gen.bus], slack]
    pmax = np.r_[net.gen.max_p_mw.values, net.ext_grid.max_p_mw.values].astype(float)
    units_csv = pd.read_csv(d / "generators_ac.csv") if (d / "generators_ac.csv").exists() else None
    if units_csv is not None and float(units_csv.p_min_mw.abs().max()) > 0:
        # 直流几档（包括文档 13 的对照 A）都把机组有功下限取为 0。本算例的下限全是 0；换了电网而下限不为 0 时，不能悄悄忽略。
        raise SystemExit("机组有功下限不全为 0：直流对照程序按下限为 0 编写，不适用于这份数据")
    load = np.zeros(nb)
    for b, p in zip(net.load.bus, net.load.p_mw):
        load[lk[b]] += p
    f, t = br[:, F_BUS].real.astype(int), br[:, T_BUS].real.astype(int)
    g = nx.Graph()
    g.add_nodes_from(range(nb))
    cnt = {}
    for k in range(len(f)):
        g.add_edge(f[k], t[k])
        cnt[frozenset((f[k], t[k]))] = cnt.get(frozenset((f[k], t[k])), 0) + 1
    bridges = {frozenset(e) for e in nx.bridges(g)}
    outages = [k for k in range(len(f)) if not (frozenset((f[k], t[k])) in bridges and cnt[frozenset((f[k], t[k]))] == 1)]
    return dict(ppc=ppc, nb=nb, f=f, t=t, slack=slack, gb=gb, pmax=pmax, load=load, bus=int(lk[task["bus"] if bus is None else bus]),
                normal=lim.normal_mva.values.astype(float), emerg=lim.emergency_mva.values.astype(float), names=list(lim.branch_id), outages=outages,
                units=[f"gen_{i}" for i in net.gen.index] + ["ext_grid_0"], net=net)


def _interval(a, c, lim, lo, hi, tag, who):
    """|a + c·P| ≤ lim 对 P 的限制，与已有区间 [lo, hi] 求交。who 记下两端各由哪条约束决定。"""
    if abs(c) < 1e-12:
        if abs(a) > lim + 1e-9:
            return np.inf, -np.inf, who
        return lo, hi, who
    p1, p2 = sorted(((lim - a) / c, (-lim - a) / c))
    if p1 > lo:
        lo, who = p1, dict(who, lower=tag)
    if p2 < hi:
        hi, who = p2, dict(who, upper=tag)
    return lo, hi, who


def _report(lo, hi, who, n1):
    """规则 A 的三种情况（文档 21 第 5 节第 4 条）。"""
    if hi < max(lo, 0.0) - 1e-9:
        return dict(case="none", dc_mw=None, range=None, binding=None, n1=n1)
    if lo <= 1e-9:
        hi = max(0.0, float(hi))                               # 上端因舍入落在 0 的负侧一点点时取 0，免得后面把一个极小的负数当作容量
        return dict(case="normal", dc_mw=hi, range=[0.0, hi], binding=who.get("upper"), n1=n1)
    return dict(case="background_violates", dc_mw=float(hi), range=[float(lo), float(hi)], binding=who.get("upper"), binding_lower=who.get("lower"), n1=n1)


def rule_a_dispatch(pmax, load_total, dc):
    return pmax * (load_total + dc) / pmax.sum()


def dc_a(task_dir, bus=None, n1=True) -> dict:
    """规则 A：每台机组出力 = 最大出力 ×（全网总负荷 + 数据中心功率）÷ 全部机组最大出力之和。分布因子的做法。"""
    m = _read(task_dir, bus)
    ppc = m["ppc"]
    H = np.real(makePTDF(ppc["baseMVA"], ppc["bus"], ppc["branch"], slack=m["slack"]))
    L, G = m["load"].sum(), m["pmax"].sum()

    def inj(dc):
        w = -m["load"].copy()
        np.add.at(w, m["gb"], rule_a_dispatch(m["pmax"], L, dc))
        w[m["bus"]] -= dc
        return w
    f0, f1 = H @ inj(0.0), H @ inj(1.0)
    a0, c0 = f0, f1 - f0
    lo, hi, who = 0.0, G - L, dict(upper="generation_adequacy")
    for k in range(len(a0)):
        lo, hi, who = _interval(a0[k], c0[k], m["normal"][k], lo, hi, (m["names"][k], "base"), who)
    for o in (m["outages"] if n1 else ()):
        den = 1 - (H[o, m["f"][o]] - H[o, m["t"][o]])
        lodf = (H[:, m["f"][o]] - H[:, m["t"][o]]) / den
        a, c = a0 + lodf * a0[o], c0 + lodf * c0[o]
        for k in range(len(a0)):
            if k != o:
                lo, hi, who = _interval(a[k], c[k], m["emerg"][k], lo, hi, (m["names"][k], m["names"][o]), who)
    r = _report(lo, hi, who, n1)
    if r["dc_mw"] is not None:
        r["p_mw"] = {u: float(v) for u, v in zip(m["units"], rule_a_dispatch(m["pmax"], L, r["dc_mw"]))}
    return r


# ---------- 第二条独立路径 ----------
def _bmatrix(m, out=None):
    """自己拼直流导纳矩阵。支路电纳 1/(x·变比)，变比为 0 的按 1。返回 (去掉平衡节点后的矩阵, 各支路电纳, 保留的节点)。"""
    br = m["ppc"]["branch"]
    x, tap = br[:, BR_X].real, br[:, TAP].real
    b = 1.0 / (x * np.where(tap == 0, 1.0, tap))
    if out is not None:
        b = b.copy()
        b[out] = 0.0
    B = np.zeros((m["nb"], m["nb"]))
    for k in range(len(b)):
        i, j = m["f"][k], m["t"][k]
        B[i, i] += b[k]
        B[j, j] += b[k]
        B[i, j] -= b[k]
        B[j, i] -= b[k]
    keep = [i for i in range(m["nb"]) if i != m["slack"]]
    return B[np.ix_(keep, keep)], b, keep


def _flows(m, w, out=None):
    Br, b, keep = _bmatrix(m, out)
    th = np.zeros(m["nb"])
    th[keep] = np.linalg.solve(Br, w[keep] / m["ppc"]["baseMVA"])
    return b * (th[m["f"]] - th[m["t"]]) * m["ppc"]["baseMVA"]


def dc_a_independent(task_dir, bus=None, n1=True) -> dict:
    m = _read(task_dir, bus)
    L, G = m["load"].sum(), m["pmax"].sum()

    def inj(dc):
        w = -m["load"].copy()
        for i, g in zip(m["gb"], rule_a_dispatch(m["pmax"], L, dc)):
            w[i] += g
        w[m["bus"]] -= dc
        return w
    lo, hi, who = 0.0, G - L, dict(upper="generation_adequacy")
    for o in [None] + (list(m["outages"]) if n1 else []):
        f0, f1 = _flows(m, inj(0.0), o), _flows(m, inj(1.0), o)
        lim = m["normal"] if o is None else m["emerg"]
        for k in range(len(f0)):
            if k != o:
                lo, hi, who = _interval(f0[k], f1[k] - f0[k], lim[k], lo, hi, (m["names"][k], "base" if o is None else m["names"][o]), who)
    return _report(lo, hi, who, n1)


def binding_constraints(m, p_mw: dict, dc_mw: float, n1=True) -> list:
    """给定发电安排和数据中心功率，列出起作用的约束：有功距限额不超过 BIND 的支路，以及它出现在基态还是哪个停运之后。
    用自建导纳矩阵逐个状态重解，与求容量时的做法无关。"""
    w = -m["load"].copy()
    for i, u in zip(m["gb"], m["units"]):
        w[i] += p_mw[u]
    w[m["bus"]] -= dc_mw
    out = []
    for o in [None] + (list(m["outages"]) if n1 else []):
        f, lim = _flows(m, w, o), (m["normal"] if o is None else m["emerg"])
        for k in range(len(f)):
            if k != o and abs(f[k]) >= lim[k] - BIND:
                out.append(dict(branch=m["names"][k], state="base" if o is None else m["names"][o], flow_mw=float(f[k]), limit_mw=float(lim[k])))
    return out


def dc_b_independent(task_dir, bus=None, n1=True) -> dict:
    """带相角变量的线性规划：变量是各机组出力、数据中心功率，以及基态和每个停运后各自的一组相角。与分布因子的做法是两种不同的建模。"""
    m = _read(task_dir, bus)
    base, nb, ng = m["ppc"]["baseMVA"], m["nb"], len(m["gb"])
    states = [None] + (list(m["outages"]) if n1 else [])
    nv = ng + 1 + len(states) * nb
    Aeq, beq, Aub, bub = [], [], [], []
    for s, o in enumerate(states):
        off = ng + 1 + s * nb
        _, b, _ = _bmatrix(m, o)
        for i in range(nb):                                     # 节点功率平衡：出力 − 负荷 − 数据中心 = Σ 流出
            row = np.zeros(nv)
            for k in range(len(b)):
                if m["f"][k] == i:
                    row[off + i] += b[k] * base
                    row[off + m["t"][k]] -= b[k] * base
                elif m["t"][k] == i:
                    row[off + i] += b[k] * base
                    row[off + m["f"][k]] -= b[k] * base
            for j, gbus in enumerate(m["gb"]):
                if gbus == i:
                    row[j] -= 1.0
            if i == m["bus"]:
                row[ng] += 1.0
            Aeq.append(row)
            beq.append(-m["load"][i])
        row = np.zeros(nv)
        row[off + m["slack"]] = 1.0
        Aeq.append(row)
        beq.append(0.0)
        lim = m["normal"] if o is None else m["emerg"]
        for k in range(len(b)):
            if k == o:
                continue
            row = np.zeros(nv)
            row[off + m["f"][k]], row[off + m["t"][k]] = b[k] * base, -b[k] * base
            Aub += [row, -row]
            bub += [lim[k], lim[k]]
    c = np.zeros(nv)
    c[ng] = -1.0
    bounds = [(0, p) for p in m["pmax"]] + [(0, None)] + [(None, None)] * (len(states) * nb)
    for method in ("highs-ds", "highs-ipm", "highs"):
        res = linprog(c, A_ub=np.array(Aub), b_ub=np.array(bub), A_eq=np.array(Aeq), b_eq=np.array(beq), bounds=bounds, method=method)
        if res.status in (0, 2):
            break
    if res.status == 0:
        return dict(dc_mw=float(res.x[ng]), outcome="optimal")
    return dict(dc_mw=float("nan"), outcome="infeasible" if res.status == 2 else "solver_failure", status=int(res.status), message=str(res.message))


def capacities(task_dir, bus=None) -> dict:
    """一个位置的三个直流量，两条路径各算一遍并对照，再做包含关系检查。任何一项不符都在 problems 里列出。"""
    import time
    secs = {}

    def timed(name, fn, *args, **kw):
        t0 = time.time()
        r = fn(*args, **kw)
        secs[name] = round(time.time() - t0, 3)
        return r
    a1, a2 = timed("DC_A", dc_a, task_dir, bus), timed("DC_A_independent", dc_a_independent, task_dir, bus)
    b1, n01 = timed("DC_B", dc_n1_solution, task_dir, bus), timed("DC_N0", dc_n1_solution, task_dir, bus, n1=False)
    b2, n02 = timed("DC_B_independent", dc_b_independent, task_dir, bus), timed("DC_N0_independent", dc_b_independent, task_dir, bus, n1=False)
    m = _read(task_dir, bus)
    bind = lambda r, n1: binding_constraints(m, r["p_mw"], r["dc_mw"], n1) if r.get("p_mw") else None
    num = lambda x: None if x is None or (isinstance(x, float) and np.isnan(x)) else float(x)
    A, B, N0 = num(a1["dc_mw"]), num(b1["dc_mw"]), num(n01["dc_mw"])
    problems = []
    same = lambda x, y: (x is None and y is None) or (x is not None and y is not None and abs(x - y) <= TOL)
    for name, r in (("DC-B", b1), ("DC-N0", n01), ("DC-B（第二条路径）", b2), ("DC-N0（第二条路径）", n02)):
        if r["outcome"] == "solver_failure":                   # 求解失败不是"没有可行容量"，这个位置的结果不能用
            problems.append(f"{name} 的线性规划求解失败（状态 {r.get('status')}：{r.get('message')}），不是无可行解")
    if b1["outcome"] != b2["outcome"] or n01["outcome"] != n02["outcome"]:
        problems.append(f"两条路径对有无可行解的结论不同：DC-B {b1['outcome']} 对 {b2['outcome']}，DC-N0 {n01['outcome']} 对 {n02['outcome']}")
    b2, n02 = b2["dc_mw"], n02["dc_mw"]
    if not same(A, num(a2["dc_mw"])) or a1["case"] != a2["case"] or (a1["range"] and not same(a1["range"][0], a2["range"][0])):
        problems.append(f"DC-A 两条路径不一致：{a1['case']} {a1['range']} 对 {a2['case']} {a2['range']}")
    if not same(B, num(b2)):
        problems.append(f"DC-B 两条路径不一致：{B} 对 {b2}")
    if not same(N0, num(n02)):
        problems.append(f"DC-N0 两条路径不一致：{N0} 对 {n02}")
    if A is not None and (B is None or A > B + TOL):
        problems.append(f"包含关系不满足：DC-A {A} 应不大于 DC-B {B}")
    if B is not None and (N0 is None or B > N0 + TOL):
        problems.append(f"包含关系不满足：DC-B {B} 应不大于 DC-N0 {N0}")
    a1 = dict(a1, binding_all=bind(a1, True))
    return dict(DC_A=a1, DC_A_independent=a2, DC_B=dict(dc_mw=B, p_mw=b1["p_mw"], independent=num(b2), outcome=b1["outcome"], binding_all=bind(b1, True)),
                DC_N0=dict(dc_mw=N0, p_mw=n01["p_mw"], independent=num(n02), outcome=n01["outcome"], binding_all=bind(n01, False)), seconds=secs,
                problems=problems, ok=not problems)


# ---------- 问题二：直流方案在交流规则下是否合规 ----------
def completions(task_dir, dual, dc_mw, p_mw, reference_plan) -> dict:
    """p_mw 是直流方案里各机组（含平衡机）的有功。平衡机的有功在交流里由潮流决定，不指定。数据中心的无功由校验器按题目的功率因数加上。"""
    net = pp.from_json(str(Path(task_dir) / "network.json"))
    lo, hi = json.loads((Path(task_dir) / "task_ac.json").read_text(encoding="utf-8"))["v_set"]
    orig = {f"gen_{i}": float(np.clip(net.gen.vm_pu.at[i], lo, hi)) for i in net.gen.index}
    orig["ext_grid_0"] = float(np.clip(net.ext_grid.vm_pu.iloc[0], lo, hi))
    out = {}
    for name, vm in (("A_original_setpoints", orig), ("B_reference_setpoints", dict(reference_plan["vm_pu"]))):
        plan = dict(dc_mw=float(dc_mw), p_mw={u: float(v) for u, v in p_mw.items() if u != "ext_grid_0"}, vm_pu=vm)
        r = dual.verify(plan)
        row = dict(status=r["status"], n_common=r.get("n_common"), violation_kinds=r.get("violation_kinds"), reason=r.get("reason"), errors=r.get("errors"), plan=plan,
                   dual=r)                                     # 合并判定的完整输出：两套各自的结论和越限项数、共同确认的越限清单、只有一套报出的项、最大数值差
        if r["status"] != "bad_input":
            q = dual.a.verify(plan, "full", keep=True)["quantities"].get("base")
            if q is not None:
                row.update(slack_p_ac=float(q["slack_p"]), slack_p_dc=float(p_mw["ext_grid_0"]), slack_p_extra=float(q["slack_p"] - p_mw["ext_grid_0"]))
        out[name] = row
    return out


# ---------- 问题三：固定容量，重新求交流调度 ----------
def fixed_capacity(task_dir, dual, dc_mw, reference_plan, frozen_reference_mw, log=lambda s: None) -> dict:
    """可行性求解，不是求最大容量：默认缓冲，六个初值各解一次，不重启；任何一个得到经两套校验确认的合规方案就结束。"""
    from .acnlp import FastAC
    from .acopt import ACModel
    m = ACModel.from_dir(task_dir)
    fast, tries, found = FastAC(m), [], None
    for start in Q3_STARTS:
        x0 = m.pack(reference_plan) if start == "reference" else O.start_point(m, start)
        try:
            x, worst = fast.nlp(x0, margin=O.MARGIN, fix_dc=float(dc_mw))
            plan, r = m.unpack(x), None
            held = abs(float(plan["dc_mw"]) - float(dc_mw)) <= HOLD        # 方案原样送去校验，不改写其中的容量；求解器没有把容量固定住就不算数
            if held:
                r = dual.verify(plan)
                st = r["status"]
            else:
                st = "capacity_not_held"
        except Exception as e:                                # 求解器在这个初值上失败：照实记录，接着试下一个
            plan, st, worst, r = None, f"solver_error: {e!r}", None, None
        tries.append(dict(start=start, dual_status=st, solver_worst=None if worst is None else float(worst), plan=plan,
                          returned_dc_mw=None if plan is None else float(plan["dc_mw"]),
                          dual=None if r is None else {k: r.get(k) for k in ("status", "reason", "status_a", "status_b", "n_violations_a", "n_violations_b", "n_common", "violation_kinds", "violations", "max_diff", "consistent")}))
        log(f"   固定 {dc_mw:.4f} MW，初值 {start}：{st}")
        if st == "feasible":
            found = plan
            break
    return dict(dc_mw=float(dc_mw), found=found is not None, plan=found, tries=tries, stopped_at=tries[-1]["start"] if found else None,
                above_frozen_reference=bool(found is not None and dc_mw > frozen_reference_mw),
                wording="找到了合规方案" if found else "没有找到合规方案（不是不可行的证明）")
