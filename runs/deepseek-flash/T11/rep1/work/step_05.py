import pandapower as pp, numpy as np, pandas as pd, networkx as nx, json
net = pp.from_json('network.json')
G=nx.Graph()
for _,r in net.line.iterrows(): G.add_edge(int(r.from_bus),int(r.to_bus),key=('line',r.name))
for i,r in net.trafo.iterrows(): G.add_edge(int(r.hv_bus),int(r.lv_bus),key=('trafo',i))
print('base connected:', nx.is_connected(G), G.number_of_nodes(), G.number_of_edges())
print(sorted(G.nodes()))
# check each outage
lim=pd.read_csv('limits.csv')
for idx,r in lim.iterrows():
    G2=G.copy()
    if r.branch_id.startswith('line'): k=int(r.branch_id.split('_')[1]); G2.remove_edge(int(r.from_bus),int(r.to_bus),key=('line',k))
    else:
        k=int(r.branch_id.split('_')[1]); G2.remove_edge(int(r.from_bus),int(r.to_bus),key=('trafo',k))
    if not nx.is_connected(G2): print('disconnect:',r.branch_id, [len(c) for c in nx.connected_components(G2)])
