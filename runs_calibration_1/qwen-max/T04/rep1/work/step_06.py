import pandapower as pp
import numpy as np, pandas as pd, json, networkx as nx

net = pp.from_json('network.json')
limits = pd.read_csv('limits.csv')
gens = pd.read_csv('generators.csv')
nbus = len(net.bus)
branches = []  # (kind, idx, from, to)
for _, r in limits.iterrows():
    kind, idx = r.branch_id.split('_'); idx = int(idx)
    if kind == 'line':
        f, t = int(net.line.at[idx,'from_bus']), int(net.line.at[idx,'to_bus'])
        assert f == r.from_bus and t == r.to_bus
    else:
        f, t = int(net.trafo.at[idx,'hv_bus']), int(net.trafo.at[idx,'lv_bus'])
        assert f == r.from_bus and t == r.to_bus
    branches.append((kind, idx, f, t))
nb = len(branches)

def get_flows(n):
    fl = np.concatenate([n.res_line.p_from_mw.values, n.res_trafo.p_hv_mw.values])
    return fl

# zero-injection network
net0 = pp.from_json('network.json')
net0.load.loc[:, ['p_mw','q_mvar']] = 0.0
net0.gen.loc[:, 'p_mw'] = 0.0
net0.sgen.loc[:, ['p_mw','q_mvar']] = 0.0
net0.shunt.loc[:, 'q_mvar'] = 0.0

pp.rundcpp(net0)
f0 = get_flows(net0)
print("f0 max abs:", np.abs(f0).max())

H = np.zeros((nb, nbus))
tmp = pp.create_sgen(net0, bus=0, p_mw=1.0)
for b in range(nbus):
    net0.sgen.at[tmp, 'bus'] = b
    pp.rundcpp(net0)
    H[:, b] = get_flows(net0)
np.save('H.npy', H); np.save('f0.npy', f0)

# connectivity for each contingency
G = nx.Graph()
G.add_nodes_from(range(nbus))
for kind, idx, f, t in branches:
    G.add_edge(f, t, key=(kind, idx))
connected_out = []
for k, (kind, idx, f, t) in enumerate(branches):
    Gm = nx.MultiGraph()
    Gm.add_nodes_from(range(nbus))
    for j, (k2, i2, f2, t2) in enumerate(branches):
        if j != k: Gm.add_edge(f2, t2)
    connected_out.append(nx.is_connected(Gm))
print("islanding outages:", [branches[k][0]+'_'+str(branches[k][1]) for k in range(nb) if not connected_out[k]])

# LODF check: denom
den = np.array([1 - (H[k, branches[k][2]] - H[k, branches[k][3]]) for k in range(nb)])
print("denoms near zero:", [(k, den[k]) for k in range(nb) if abs(den[k]) < 1e-8])
np.save('conn.npy', np.array(connected_out))
print(H.shape)