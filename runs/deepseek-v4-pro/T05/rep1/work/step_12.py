import pandas as pd, networkx as nx
limits = pd.read_csv('limits.csv')
# Build multigraph with all branches as edges, count parallel
MG = nx.MultiGraph(); MG.add_nodes_from(range(24))
for _,r in limits.iterrows(): MG.add_edge(r.from_bus, r.to_bus, key=r.branch_id)
print('n edges', MG.number_of_edges(), 'n nodes', MG.number_of_nodes())
skipped=[]
for _,r in limits.iterrows():
    H=MG.copy()
    # remove one edge with key branch_id
    # find key
    keys=[k for k in H[r.from_bus][r.to_bus] if H[r.from_bus][r.to_bus][k].get('branch_id')==r.branch_id]
    # Actually we didn't set branch_id in key? MG.add_edge(..., key=r.branch_id) key is branch_id, so remove_edge(r.from_bus,r.to_bus,key=r.branch_id)
    H.remove_edge(r.from_bus, r.to_bus, key=r.branch_id)
    if not nx.is_connected(H):
        skipped.append(r.branch_id)
print('correct skipped outages:', skipped)
print('count considered', len(limits)-len(skipped))
# also check simple graph skipped
G=nx.Graph(); G.add_nodes_from(range(24))
for _,r in limits.iterrows(): G.add_edge(r.from_bus,r.to_bus)
simple_skipped=[]
for _,r in limits.iterrows():
    H=G.copy(); H.remove_edge(r.from_bus,r.to_bus)
    if not nx.is_connected(H): simple_skipped.append(r.branch_id)
print('simple skipped', simple_skipped)
