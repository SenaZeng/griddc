import pandapower as pp, pandas as pd, numpy as np, json, networkx as nx

net = pp.from_json('network.json')
gen_tab = pd.read_csv('generators.csv')
Ptot = gen_tab.p_max_mw.sum()
Pbg = net.load.p_mw.sum()
print('Ptot',Ptot,'Pbg',Pbg)

# verify branch tables match limits.csv
lim = pd.read_csv('limits.csv')
for _,r in lim.iterrows():
    kind, idx = r.branch_id.split('_'); idx=int(idx)
    if kind=='line':
        assert net.line.at[idx,'from_bus']==r.from_bus and net.line.at[idx,'to_bus']==r.to_bus, r.branch_id
    else:
        assert net.trafo.at[idx,'hv_bus']==r.from_bus and net.trafo.at[idx,'lv_bus']==r.to_bus, r.branch_id
print('branch mapping ok')
print(net.line[['from_bus','to_bus','x','length_km','parallel','in_service']].head(3))
print(net.trafo[['hv_bus','lv_bus','vk_percent','sn_mva','vn_hv_kv','vn_lv_kv','shift_degree','tap_pos','tap_side','tap_neutral','tap_step_percent']].to_string())
# build graph connectivity
G = nx.Graph()
for i,r in net.line.iterrows(): G.add_edge(r.from_bus,r.to_bus,key=('line',i))
for i,r in net.trafo.iterrows(): G.add_edge(r.hv_bus,r.lv_bus,key=('trafo',i))
print('n components', nx.number_connected_components(G), 'nodes', G.number_of_nodes(), 'edges', G.number_of_edges())
print([len(c) for c in nx.connected_components(G)])
