import pandapower as pp, numpy as np, pandas as pd, json, networkx as nx, time

net = pp.from_json('network.json')
gen_csv = pd.read_csv('generators.csv')
lim = pd.read_csv('limits.csv')
print('sum pmax', gen_csv.p_max_mw.sum())
print('bg load sum', net.load.p_mw.sum())
print('bus of units', gen_csv.groupby('bus').p_max_mw.sum().to_dict())

# connectivity
G = nx.Graph()
for i,r in net.line.iterrows():
    G.add_edge(r.from_bus, r.to_bus, key=f'line_{i}')
for i,r in net.trafo.iterrows():
    G.add_edge(r.hv_bus, r.lv_bus, key=f'trafo_{i}')
bridges = list(nx.bridges(G)) if G.number_of_nodes()==24 else []
print('n bridges', len(bridges), bridges)
print('connected', nx.is_connected(G), G.number_of_edges())
print(lim.branch_id.tolist()==[f'line_{i}' for i in range(33)]+[f'trafo_{i}' for i in range(5)])
print(net.trafo[['hv_bus','lv_bus','sn_mva','vn_hv_kv','vn_lv_kv','vk_percent','tap_ratio','tap_side','shift_degree']].to_string())
