import json, pandapower as pp, pandas as pd, numpy as np, networkx as nx

# ---- final solution for T03 ----
net0 = pp.from_json('network.json')
gen_df = pd.read_csv('generators.csv')
limits = pd.read_csv('limits.csv')
load_profile = pd.read_csv('load_profile.csv')
h = float(load_profile.loc[load_profile.hour == 1, 'h'].iloc[0])

Pmax_total = gen_df.p_max_mw.sum()
background_load = net0.load.p_mw.sum()
bus_gen_max = gen_df.groupby('bus')['p_max_mw'].sum().to_dict()

def build_net(Pdc):
    net = pp.from_json('network.json')
    net.gen.in_service = False
    net.sgen.in_service = False
    net.load.in_service = True
    if Pdc != 0:
        pp.create_load(net, 1, p_mw=float(Pdc), q_mvar=0, name='dc')
    alpha = (background_load + float(Pdc)) / Pmax_total
    for bus, pmax in bus_gen_max.items():
        pp.create_sgen(net, int(bus), p_mw=float(pmax * alpha), q_mvar=0,
                       name=f'unit_bus_{bus}')
    return net

def branch_flows(net):
    return np.concatenate([
        net.res_line.p_from_mw.to_numpy(dtype=float),
        net.res_trafo.p_hv_mw.to_numpy(dtype=float),
    ])

def connected_without(net, k):
    n_line = len(net.line)
    G = nx.Graph()
    G.add_nodes_from(net.bus.index.tolist())
    for idx, row in net.line.iterrows():
        if int(row.in_service) and idx != (k if k < n_line else -1):
            G.add_edge(int(row.from_bus), int(row.to_bus))
    for idx, row in net.trafo.iterrows():
        if int(row.in_service) and (idx + n_line) != k:
            G.add_edge(int(row.hv_bus), int(row.lv_bus))
    return nx.is_connected(G)

def run_case(k=None):
    f0 = f1 = None
    for Pdc in (0.0, 1.0):
        net = build_net(Pdc)
        if k is not None:
            if k < len(net.line):
                net.line.at[k, 'in_service'] = False
            else:
                net.trafo.at[k - len(net.line), 'in_service'] = False
        pp.rundcpp(net, check_connectivity=False)
        if Pdc == 0:
            f0 = branch_flows(net)
        else:
            f1 = branch_flows(net)
    return f0, f1 - f0

# feasibility interval [lo, hi] for Pdc >= 0
lo, hi = 0.0, np.inf

def add_constraint(F0, S, limit):
    global lo, hi
    if abs(S) < 1e-13:
        return abs(F0) <= limit + 1e-9
    if S > 0:
        a = (-limit - F0) / S
        b = (limit - F0) / S
    else:
        a = (limit - F0) / S
        b = (-limit - F0) / S
    if a > b:
        return False
    lo = max(lo, a)
    hi = min(hi, b)
    return True

# Normal state
F0, S = run_case(None)
for j, row in limits.iterrows():
    add_constraint(F0[j], S[j], row.normal_mw)

# N-1 states (connected cases only)
for k, row in limits.iterrows():
    if not connected_without(build_net(0.0), k):
        continue
    F0k, Sk = run_case(k)
    for j, lrow in limits.iterrows():
        if j == k:
            continue
        add_constraint(F0k[j], Sk[j], lrow.emergency_mw)

# Refine the binding upper bound with a wider finite-difference step.
# The binding constraint is outage line_8 -> branch line_0.
net0_b = build_net(0.0); net0_b.line.at[8, 'in_service'] = False
pp.rundcpp(net0_b, check_connectivity=False); F0_bind = net0_b.res_line.p_from_mw[0]
net1_b = build_net(100.0); net1_b.line.at[8, 'in_service'] = False
pp.rundcpp(net1_b, check_connectivity=False); F100_bind = net1_b.res_line.p_from_mw[0]
S_bind = (F100_bind - F0_bind) / 100.0
hi_refined = (limits.emergency_mw[0] - F0_bind) / S_bind
hi_refined = min(hi, hi_refined)

answer = {'value': float(hi_refined)}
with open('answer.json', 'w', encoding='utf-8') as f:
    json.dump(answer, f, ensure_ascii=False)
print('answer written:', answer)
