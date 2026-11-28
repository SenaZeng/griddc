import pandapower as pp
import pandas as pd, numpy as np, json, networkx as nx, time, os

net = pp.from_json('network.json')
gens = pd.read_csv('generators.csv')
limits = pd.read_csv('limits.csv')
Ptot = gens.p_max_mw.sum()
net.gen['min_p_mw'] = 0.0
net.sgen['min_p_mw'] = 0.0
net.ext_grid['min_p_mw'] = -1e9
net.ext_grid['max_p_mw'] = 1e9

Bg = net.load.p_mw.sum()
gen_pmax = net.gen.max_p_mw.values.astype(float)
sgen_pmax = net.sgen.max_p_mw.values.astype(float)
print('Ptot,Bg, nonslack', Ptot, Bg, gen_pmax.sum()+sgen_pmax.sum())

# Branch list from limits
branch_ids = limits.branch_id.tolist()
branch_types = [b.split('_')[0] for b in branch_ids]
branch_indices = [int(b.split('_')[1]) for b in branch_ids]
print('branches', branch_ids[:5], branch_types[:5], branch_indices[:5], len(branch_ids))

# Build graph with all branches
G = nx.Graph()
G.add_nodes_from(net.bus.index.tolist())
for i,row in net.line.iterrows():
    if row.in_service:
        G.add_edge(int(row.from_bus), int(row.to_bus), key=('line',i))
for i,row in net.trafo.iterrows():
    if row.in_service:
        G.add_edge(int(row.hv_bus), int(row.lv_bus), key=('trafo',i))
print('graph connected original', nx.is_connected(G), 'nodes', G.number_of_nodes(), 'edges', G.number_of_edges())

# Function to get connected outage status list
outage_connected=[]
for b in branch_ids:
    typ, idx = b.split('_')[0], int(b.split('_')[1])
    G2=G.copy()
    if typ=='line':
        u=int(net.line.at[idx,'from_bus']); v=int(net.line.at[idx,'to_bus'])
    else:
        u=int(net.trafo.at[idx,'hv_bus']); v=int(net.trafo.at[idx,'lv_bus'])
    # remove edge if exists; networkx may have multiple edges? We use simple graph no multiedges. 
    if G2.has_edge(u,v):
        G2.remove_edge(u,v)
    # Since there may be parallel lines between same buses, simple graph removal could remove one but if parallel still connected. But for connectivity, parallel redundancy means removing one still connected; our simple graph with has_edge only shows one edge, so remove would incorrectly think disconnected if two parallel? Need multigraph.
    # We'll redo using multigraph.
    outage_connected.append(nx.is_connected(G2))
print('using simple maybe parallel issue')

# Rebuild multigraph
MG = nx.MultiGraph()
MG.add_nodes_from(net.bus.index.tolist())
for i,row in net.line.iterrows():
    if row.in_service:
        MG.add_edge(int(row.from_bus), int(row.to_bus), key=('line',i))
for i,row in net.trafo.iterrows():
    if row.in_service:
        MG.add_edge(int(row.hv_bus), int(row.lv_bus), key=('trafo',i))
print('multigraph edges', MG.number_of_edges())
outage_connected=[]
for b in branch_ids:
    typ, idx = b.split('_')[0], int(b.split('_')[1])
    if typ=='line':
        u=int(net.line.at[idx,'from_bus']); v=int(net.line.at[idx,'to_bus'])
    else:
        u=int(net.trafo.at[idx,'hv_bus']); v=int(net.trafo.at[idx,'lv_bus'])
    MG2=MG.copy()
    # remove one edge with matching key? keys may be strings but MG edge keys? We used tuple. Better identify key index.
    for key in list(MG2[u][v].keys()):
        # key is tuple? nx can handle tuple key? 
        pass
    # Simpler: remove all edges between u,v and add back all except key? Let's use data keys.
    break
# We'll handle in main loop differently.
print('keys sample', list(MG.edges(keys=True))[:10])
