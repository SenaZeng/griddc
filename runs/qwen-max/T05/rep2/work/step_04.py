import pandapower as pp, pandas as pd, numpy as np, json, networkx as nx

net = pp.from_json('network.json')
gens = pd.read_csv('generators.csv')
lims = pd.read_csv('limits.csv')
h = float(pd.read_csv('load_profile.csv').iloc[0]['h'])

nb = len(net.bus)
bg = np.zeros(nb)
for _, r in net.load.iterrows():
    if r.in_service:
        bg[int(r.bus)] += h * r.p_mw
L = bg.sum()
G = gens.p_max_mw.sum()
print('L =', L, 'G =', G, 'adequacy headroom =', G - L)

# bus generation shares under rule A: gen at bus b = (sum pmax at b)/G * (L+x)
gshare = np.zeros(nb)
for _, r in gens.iterrows():
    gshare[int(r.bus)] += r.p_max_mw / G
print('gshare sum', gshare.sum())

# prepare net: zero all gen/sgen injections, use loads to represent net demand
net.gen['p_mw'] = 0.0
net.sgen['p_mw'] = 0.0
# ensure one load per bus
for b in range(nb):
    if not (net.load.bus == b).any():
        pp.create_load(net, bus=b, p_mw=0.0, q_mvar=0.0)
load_idx = {int(r.bus): i for i, r in net.load.iterrows()}

branch_ids = list(lims.branch_id)
def set_branch(net, bid, ins):
    kind, idx = bid.split('_'); idx = int(idx)
    if kind == 'line': net.line.at[idx, 'in_service'] = ins
    else: net.trafo.at[idx, 'in_service'] = ins

def flows(net, x):
    D = L + x
    for b in range(nb):
        net.load.at[load_idx[b], 'p_mw'] = bg[b] - gshare[b]*D + (x if b == 2 else 0.0)
    pp.rundcpp(net)
    f = {}
    for bid in branch_ids:
        kind, idx = bid.split('_'); idx = int(idx)
        if kind == 'line':
            f[bid] = net.res_line.at[idx, 'p_from_mw'] if net.line.at[idx,'in_service'] else np.nan
        else:
            f[bid] = net.res_trafo.at[idx, 'p_from_mw'] if net.trafo.at[idx,'in_service'] else np.nan
    return f

# connectivity graph
edges = [(r.from_bus, r.to_bus) for _, r in lims.iterrows()]
def connected(outage):
    g = nx.Graph(); g.add_nodes_from(range(nb))
    for bid, (u, v) in zip(branch_ids, edges):
        if bid != outage: g.add_edge(u, v)
    return nx.is_connected(g)

scenarios = [None] + [b for b in branch_ids if connected(b)]
print('scenarios:', len(scenarios), 'skipped:', [b for b in branch_ids if not connected(b)])

data = {}
for out in scenarios:
    for bid in branch_ids: set_branch(net, bid, True)
    if out is not None: set_branch(net, out, False)
    f0 = flows(net, 0.0); f1 = flows(net, 1.0)
    data[out] = {bid: (f0[bid], f1[bid]-f0[bid]) for bid in branch_ids}

import pickle
pickle.dump({'data': data, 'L': L, 'G': G, 'lims': lims, 'branch_ids': branch_ids}, open('model.pkl','wb'))
print('base flows x=0:', {k: round(v[0],3) for k,v in data[None].items()})