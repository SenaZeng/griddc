import json
solve_code = '''import json
import pandas as pd
import numpy as np
import pandapower as pp
from pandapower import rundcpp
import networkx as nx

# Read data
gens = pd.read_csv("generators.csv")
limits = pd.read_csv("limits.csv")
net0 = pp.from_json("network.json")
Pload_total = net0.load.p_mw.sum()
Pmax_total = gens.p_max_mw.sum()
load_by_bus = net0.load.groupby("bus")["p_mw"].sum().to_dict()
branch_ids = list(limits.branch_id)

def bti(bid):
    typ, idx = bid.split("_")
    return typ, int(idx)

# base graph and outages that disconnect the network (skipped)
Gbase = nx.Graph(); Gbase.add_nodes_from(net0.bus.index)
for _, r in net0.line.iterrows():
    if r.in_service: Gbase.add_edge(int(r.from_bus), int(r.to_bus))
for _, r in net0.trafo.iterrows():
    if r.in_service: Gbase.add_edge(int(r.hv_bus), int(r.lv_bus))
disconnecting = set()
for bid in branch_ids:
    typ, idx = bti(bid)
    G = Gbase.copy()
    if typ == "line":
        r = net0.line.loc[idx]; u, v = int(r.from_bus), int(r.to_bus)
    else:
        r = net0.trafo.loc[idx]; u, v = int(r.hv_bus), int(r.lv_bus)
    if G.has_edge(u, v): G.remove_edge(u, v)
    if not nx.is_connected(G): disconnecting.add(bid)

def build_net(Pdc):
    net = pp.from_json("network.json")
    net.load.drop(net.load.index, inplace=True)
    net.gen.drop(net.gen.index, inplace=True)
    net.sgen.drop(net.sgen.index, inplace=True)
    for b, p in load_by_bus.items():
        val = p + (Pdc if b == 2 else 0.0)
        if val != 0:
            pp.create_load(net, b, p_mw=val, q_mvar=0, name=f"load_{b}")
    totalP = Pload_total + Pdc
    for _, g in gens.iterrows():
        pg = g.p_max_mw * totalP / Pmax_total
        if pg != 0:
            pp.create_gen(net, int(g.bus), p_mw=pg, vm_pu=1.02, name=str(g.gen_id))
    return net

def get_flows(net):
    rundcpp(net)  # default pandapower DC model
    return net.res_line.p_from_mw.values.copy(), net.res_trafo.p_hv_mw.values.copy()

def collect_flows(Pdc):
    net = build_net(Pdc)
    lf, tf = get_flows(net)
    rows = []
    for i, f in enumerate(lf):
        bid = f"line_{i}"
        lim = limits.loc[limits.branch_id == bid, "normal_mw"].values[0]
        rows.append(("normal", bid, None, float(f), float(lim)))
    for i, f in enumerate(tf):
        bid = f"trafo_{i}"
        lim = limits.loc[limits.branch_id == bid, "normal_mw"].values[0]
        rows.append(("normal", bid, None, float(f), float(lim)))
    for out in branch_ids:
        if out in disconnecting:
            continue
        typ, idx = bti(out)
        if typ == "line": net.line.loc[idx, "in_service"] = False
        else: net.trafo.loc[idx, "in_service"] = False
        lf, tf = get_flows(net)
        if typ == "line": net.line.loc[idx, "in_service"] = True
        else: net.trafo.loc[idx, "in_service"] = True
        for i, f in enumerate(lf):
            bid = f"line_{i}"
            if bid == out: continue
            lim = limits.loc[limits.branch_id == bid, "emergency_mw"].values[0]
            rows.append(("n-1", bid, out, float(f), float(lim)))
        for i, f in enumerate(tf):
            bid = f"trafo_{i}"
            if bid == out: continue
            lim = limits.loc[limits.branch_id == bid, "emergency_mw"].values[0]
            rows.append(("n-1", bid, out, float(f), float(lim)))
    return rows

# DC flows are affine in Pdc: f = f0 + c * Pdc.
F0 = collect_flows(0.0)
F1 = collect_flows(100.0)
constraints = []
for (case, bid, out, f0, lim), (_, _, _, f1, _) in zip(F0, F1):
    c = (f1 - f0) / 100.0
    # feasible interval from |f0 + c*P| <= lim
    if abs(c) < 1e-12:
        upper = float("inf") if abs(f0) <= lim else -float("inf")
    else:
        a = (-lim - f0) / c
        b = (lim - f0) / c
        upper = max(a, b)
    constraints.append((case, bid, out, f0, c, lim, upper))

Pmax = min(u for u in [x[-1] for x in constraints] if np.isfinite(u) and u >= 0)
active = []
for case, bid, out, f0, c, lim, upper in constraints:
    flow = f0 + c * Pmax
    if abs(flow) / lim >= 0.999:
        active.append({"branch": bid, "outage": out})
# generation adequacy
if (Pload_total + Pmax) / Pmax_total >= 0.999:
    active.append({"branch": "generation_adequacy", "outage": None})

ans = {"constraints": active}
with open("answer.json", "w", encoding="utf-8") as f:
    json.dump(ans, f, ensure_ascii=False, indent=2)
print(json.dumps(ans, indent=2))
'''
open('solve.py','w',encoding='utf-8').write(solve_code)
print('solve.py written')
