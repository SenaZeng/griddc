import pandas as pd, networkx as nx
limits = pd.read_csv('limits.csv')
G = nx.Graph()
G.add_nodes_from(range(24))
for _,r in limits.iterrows():
    G.add_edge(r.from_bus, r.to_bus, branch=r.branch_id)
print('base connected', nx.is_connected(G))
bridges=[]
for _,r in limits.iterrows():
    H=G.copy(); H.remove_edge(r.from_bus,r.to_bus)
    if not nx.is_connected(H):
        bridges.append(r.branch_id)
print('outages disconnected (skip):', bridges)
print('count considered', len(limits)-len(bridges))
