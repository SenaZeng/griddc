import pandapower as pp, numpy as np, pandas as pd, networkx as nx
net = pp.from_json('network.json')
G=nx.MultiGraph()
for i,r in net.line.iterrows(): G.add_edge(int(r.from_bus),int(r.to_bus),key=('line',i))
for i,r in net.trafo.iterrows(): G.add_edge(int(r.hv_bus),int(r.lv_bus),key=('trafo',i))
lim=pd.read_csv('limits.csv'); disc=[]
for _,r in lim.iterrows():
    G2=G.copy(); k=int(r.branch_id.split('_')[1]); key=('line' if r.branch_id.startswith('line') else 'trafo',k)
    G2.remove_edge(int(r.from_bus),int(r.to_bus),key=key)
    Gs=nx.Graph(G2)
    if not nx.is_connected(Gs): disc.append((r.branch_id,[len(c) for c in nx.connected_components(Gs)]))
print(disc)
