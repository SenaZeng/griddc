"""对照 A：直流模型、无网损、出力自由安排、预防性 N-1 下，某母线可接入的最大数据中心功率（线性规划，精确）。
限额与交流题相同的数值，但按有功潮流考核。只用作对照，不用于判分。"""
import json
from pathlib import Path

import networkx as nx
import numpy as np
import pandapower as pp
import pandas as pd
from pandapower.pypower.idx_brch import F_BUS, T_BUS
from pandapower.pypower.makePTDF import makePTDF
from scipy.optimize import linprog


def dc_n1_capacity(task_dir, bus=None) -> float:
    """文档 13 的对照 A，也就是文档 21 的 DC-B。数值与拆分之前完全相同。"""
    return dc_n1_solution(task_dir, bus)["dc_mw"]


def dc_n1_solution(task_dir, bus=None, n1=True) -> dict:
    """同一个线性规划，另外返回求解器给出的那份发电安排（文档 21 问题二要用，原样保存，不另挑）。
    n1=False 时去掉全部停运约束，得到辅助量 DC-N0。没有可行解时 dc_mw 为 nan、p_mw 为 None。"""
    d = Path(task_dir)
    net = pp.from_json(str(d / "network.json"))
    task = json.loads((d / "task_ac.json").read_text(encoding="utf-8"))
    bus = task["bus"] if bus is None else bus
    lim = pd.read_csv(d / "limits_ac.csv")
    pp.rundcpp(net)
    ppc, lk = net._ppc, net._pd2ppc_lookups["bus"]
    br, nb = ppc["branch"], ppc["bus"].shape[0]
    nl = br.shape[0]
    slack = int(lk[net.ext_grid.bus.iloc[0]])
    H = np.real(makePTDF(ppc["baseMVA"], ppc["bus"], br, slack=slack))
    f, t = br[:, F_BUS].real.astype(int), br[:, T_BUS].real.astype(int)
    normal, emerg = lim.normal_mva.values, lim.emergency_mva.values      # 与 ppc 支路顺序一致：先线路后变压器
    gb = np.r_[[lk[b] for b in net.gen.bus], slack]
    pmax = np.r_[net.gen.max_p_mw.values, net.ext_grid.max_p_mw.values]
    load = np.zeros(nb)
    for b, p in zip(net.load.bus, net.load.p_mw):
        load[lk[b]] += p
    ng = len(gb)
    M = np.zeros((nb, ng + 1))            # 变量：各机组出力、数据中心功率；注入 = M x − load
    M[gb, np.arange(ng)] = 1
    M[lk[bus], ng] = -1
    g = nx.Graph()
    g.add_nodes_from(range(nb))
    cnt = {}
    for k in range(nl):
        g.add_edge(f[k], t[k])
        cnt[frozenset((f[k], t[k]))] = cnt.get(frozenset((f[k], t[k])), 0) + 1
    bridges = {frozenset(e) for e in nx.bridges(g)}
    A0, b0 = H @ M, H @ load
    rows, rhs = [A0, -A0], [normal + b0, normal - b0]
    for k in (range(nl) if n1 else ()):
        e = frozenset((f[k], t[k]))
        if e in bridges and cnt[e] == 1:
            continue
        L = (H[:, f[k]] - H[:, t[k]]) / (1 - (H[k, f[k]] - H[k, t[k]]))
        keep = np.arange(nl) != k
        Ak, bk = A0 + np.outer(L, A0[k]), b0 + L * b0[k]
        rows += [Ak[keep], -Ak[keep]]
        rhs += [emerg[keep] + bk[keep], emerg[keep] - bk[keep]]
    c = np.zeros(ng + 1)
    c[-1] = -1
    res = linprog(c, A_ub=np.vstack(rows), b_ub=np.concatenate(rhs), A_eq=np.r_[np.ones(ng), -1.0][None, :], b_eq=[load.sum()],
                  bounds=[(0, p) for p in pmax] + [(0, None)], method="highs")
    if res.status != 0:                                   # 2 是求解器判定无可行解；其余（迭代上限、数值困难等）是求解失败，不能当作无可行容量
        return dict(dc_mw=float("nan"), p_mw=None, status=int(res.status), outcome="infeasible" if res.status == 2 else "solver_failure", message=str(res.message))
    names = [f"gen_{i}" for i in net.gen.index] + ["ext_grid_0"]
    return dict(dc_mw=float(res.x[-1]), p_mw={u: float(v) for u, v in zip(names, res.x[:ng])}, status=0, outcome="optimal")
