import pandapower as pp, numpy as np, json, pandas as pd, networkx as nx, warnings
warnings.filterwarnings('ignore')

net0 = pp.from_json('network.json')
nb = len(net0.bus)
br_ids = [f'line_{i}' for i in range(len(net0.line))] + [f'trafo_{i}' for i in range(len(net0.trafo))]
limits = pd.read_csv('limits.csv')
assert list(limits.branch_id) == br_ids, (list(limits.branch_id), br_ids)

def branch_edges(n):
    E = []
    for _,r in n.line.iterrows(): E.append((int(r.from_bus), int(r.to_bus)))
    for _,r in n.trafo.iterrows(): E.append((int(r.hv_bus), int(r.lv_bus)))
    return E

def connected(n):
    G = nx.Graph(); G.add_nodes_from(range(nb))
    for a,b in branch_edges(n): G.add_edge(a,b)
    return nx.is_connected(G)

def flows(n):
    return np.concatenate([n.res_line.p_from_mw.values, n.res_trafo.p_hv_mw.values])

def setup_net(out_idx=None):
    n = pp.from_json('network.json')
    n.load.drop(n.load.index, inplace=True)
    n.gen.drop(n.gen.index, inplace=True)
    n.sgen.drop(n.sgen.index, inplace=True)
    n.shunt.drop(n.shunt.index, inplace=True)
    n.ext_grid.at[n.ext_grid.index[0],'bus'] = slack_bus
    if out_idx is not None:
        if out_idx < len(n.line):
            n.line.at[out_idx,'in_service'] = False
        else:
            n.trafo.at[out_idx-len(n.line),'in_service'] = False
    sgen_idx = [pp.create_sgen(n, bus=i, p_mw=0.0) for i in range(nb)]
    load_idx = pp.create_load(n, bus=slack_bus, p_mw=0.0)
    return n, sgen_idx, load_idx

slack_bus = 12
# base H
def compute_H(out_idx=None):
    n, sgen_idx, load_idx = setup_net(out_idx)
    H = np.zeros((len(br_ids), nb))
    for i in range(nb):
        n.sgen.loc[sgen_idx, 'p_mw'] = 0.0
        n.load.loc[load_idx, 'p_mw'] = 0.0
        if i != slack_bus:
            n.sgen.at[sgen_idx[i], 'p_mw'] = 1.0
            n.load.at[load_idx, 'p_mw'] = 1.0
        pp.rundcpp(n)
        H[:, i] = flows(n)
    return H

H0 = compute_H(None)
print(H0.shape)
# sanity: column sums
print(H0[:,:5])
np.save('H0.npy', H0)

# check connectivity of outages
res = {}
for k,name in enumerate(br_ids):
    n,_ ,_ = setup_net(k)
    res[name] = connected(n)
print({k:v for k,v in res.items() if not v})
json.dump(res, open('conn.json','w'))
