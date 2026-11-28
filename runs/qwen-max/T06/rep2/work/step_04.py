import json, numpy as np, pandas as pd, pandapower as pp, networkx as nx

net0 = pp.from_json('network.json')
gens = pd.read_csv('generators.csv')
limits = pd.read_csv('limits.csv').set_index('branch_id')
h = pd.read_csv('load_profile.csv')
print(h.columns.tolist(), h.iloc[0].tolist())
task = json.load(open('task.json'))
hv = float(h.iloc[0, -1]) if h.shape[1]>1 else float(h.iloc[0,0])
# load coefficient
coef_col = [c for c in h.columns if c.lower() not in ('hour','t','time')]
hv = float(h[coef_col[0]].iloc[0])
print('h =', hv)

# modify limits for line_17
limits.loc['line_17','normal_mw'] = task['new_limits'][0]
limits.loc['line_17','emergency_mw'] = task['new_limits'][1]

L = net0.load.p_mw.sum()*hv
Gtot = gens.p_max_mw.sum()
print('L', L, 'Gtot', Gtot, 'capacity headroom', Gtot-L)

branches = []
for bid in limits.index:
    typ, idx = bid.split('_'); idx=int(idx)
    branches.append((bid, typ, idx))

def build_net(P):
    net = pp.from_json('network.json')
    net.load.p_mw = net0.load.p_mw*hv
    # clear original generation tables
    net.gen = net.gen.iloc[0:0]
    net.sgen = net.sgen.iloc[0:0]
    # all units as sgen with rule A dispatch
    total = L + P
    for _,r in gens.iterrows():
        pp.create_sgen(net, bus=int(r.bus), p_mw=r.p_max_mw*total/Gtot, q_mvar=0.0,
                       in_service=True, name=r.gen_id)
    # data center load at bus 13
    pp.create_load(net, bus=task['bus'], p_mw=P, q_mvar=0.0)
    # ext_grid stays as slack reference at bus 12 (its unit modeled as sgen above)
    return net

def flows(net):
    pp.rundcpp(net)
    f = {}
    for bid, typ, idx in branches:
        if typ=='line':
            if net.line.at[idx,'in_service']:
                f[bid] = net.res_line.at[idx,'p_from_mw']
        else:
            if net.trafo.at[idx,'in_service']:
                f[bid] = net.res_trafo.at[idx,'p_hv_mw']
    return f, net

def connected(net):
    g = nx.Graph()
    g.add_nodes_from(net.bus.index)
    for _,r in net.line[net.line.in_service].iterrows():
        g.add_edge(r.from_bus, r.to_bus)
    for _,r in net.trafo[net.trafo.in_service].iterrows():
        g.add_edge(r.hv_bus, r.lv_bus)
    return nx.is_connected(g)

# base and unit flows, intact
n0 = build_net(0.0); f0, n0 = flows(n0)
n1 = build_net(1.0); f1, n1 = flows(n1)
print('ext_grid p at P=0:', n0.res_ext_grid.p_mw.tolist())
slope = {b: f1[b]-f0[b] for b in f0}

constraints = []  # (label, bid, a, s, M)
for bid in f0:
    constraints.append(('normal', bid, f0[bid], slope[bid], limits.at[bid,'normal_mw']))

skipped = []
for bid, typ, idx in branches:
    net = build_net(0.0)
    if typ=='line': net.line.at[idx,'in_service']=False
    else: net.trafo.at[idx,'in_service']=False
    if not connected(net):
        skipped.append(bid); continue
    fc0,_ = flows(net)
    net1 = build_net(1.0)
    if typ=='line': net1.line.at[idx,'in_service']=False
    else: net1.trafo.at[idx,'in_service']=False
    fc1,_ = flows(net1)
    for b in fc0:
        constraints.append(('N-1:'+bid, b, fc0[b], fc1[b]-fc0[b], limits.at[b,'emergency_mw']))

print('skipped (islanding):', skipped)

lo, hi = 0.0, Gtot - L
binding = None
for lab, b, a, s, M in constraints:
    if abs(s) < 1e-12:
        if abs(a) > M + 1e-9:
            print('INFEASIBLE fixed:', lab, b, a, M)
        continue
    u1 = (M - a)/s; u2 = (-M - a)/s
    ub, lb = max(u1,u2), min(u1,u2)
    if ub < hi:
        hi = ub; binding = (lab,b,a,s,M)
    if lb > lo:
        lo = lb
print('feasible interval:', lo, hi)
print('binding:', binding)
P = hi
json.dump({'value': round(P,3)}, open('answer.json','w'))
print('answer', P)