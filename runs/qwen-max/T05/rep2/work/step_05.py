import pandapower as pp, pandas as pd, numpy as np, json, networkx as nx, pickle

net = pp.from_json('network.json')
gens = pd.read_csv('generators.csv')
lims = pd.read_csv('limits.csv')
h = float(pd.read_csv('load_profile.csv').iloc[0]['h'])
nb = len(net.bus)
bg = np.zeros(nb)
for _, r in net.load.iterrows():
    if r.in_service: bg[int(r.bus)] += h * r.p_mw
L = bg.sum(); G = gens.p_max_mw.sum()
gshare = np.zeros(nb)
for _, r in gens.iterrows(): gshare[int(r.bus)] += r.p_max_mw / G

net.gen['p_mw'] = 0.0; net.sgen['p_mw'] = 0.0
for b in range(nb):
    if not (net.load.bus == b).any(): pp.create_load(net, bus=b, p_mw=0.0, q_mvar=0.0)
load_idx = {int(r.bus): i for i, r in net.load.iterrows()}
branch_ids = list(lims.branch_id)

def set_branch(bid, ins):
    kind, idx = bid.split('_'); idx = int(idx)
    (net.line if kind=='line' else net.trafo).at[idx, 'in_service'] = ins

def flows(x):
    D = L + x
    for b in range(nb):
        net.load.at[load_idx[b], 'p_mw'] = bg[b] - gshare[b]*D + (x if b==2 else 0.0)
    pp.rundcpp(net)
    f = {}
    for bid in branch_ids:
        kind, idx = bid.split('_'); idx = int(idx)
        if kind=='line':
            f[bid] = net.res_line.at[idx,'p_from_mw'] if net.line.at[idx,'in_service'] else np.nan
        else:
            f[bid] = net.res_trafo.at[idx,'p_hv_mw'] if net.trafo.at[idx,'in_service'] else np.nan
    return f

edges = [(r.from_bus, r.to_bus) for _, r in lims.iterrows()]
def connected(outage):
    g = nx.Graph(); g.add_nodes_from(range(nb))
    for bid,(u,v) in zip(branch_ids, edges):
        if bid != outage: g.add_edge(u,v)
    return nx.is_connected(g)

scenarios = [None] + [b for b in branch_ids if connected(b)]
data = {}
for out in scenarios:
    for bid in branch_ids: set_branch(bid, True)
    if out is not None: set_branch(out, False)
    f0 = flows(0.0); f1 = flows(1.0)
    data[out] = {bid: (f0[bid], f1[bid]-f0[bid]) for bid in branch_ids}

pickle.dump({'data':data,'L':L,'G':G,'lims':lims,'branch_ids':branch_ids,'scenarios':scenarios}, open('model.pkl','wb'))
print('done. base a,b:')
for bid in branch_ids:
    a,b = data[None][bid]; print(bid, round(a,4), round(b,6))