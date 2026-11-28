import pandapower as pp, pandas as pd, numpy as np, networkx as nx, warnings
warnings.filterwarnings('ignore')
net=pp.from_json('network.json')
limits=pd.read_csv('limits.csv')
# Build graph of all branches (both line and trafo)
G=nx.Graph()
G.add_nodes_from(net.bus.index)
for _,r in net.line.iterrows():
    if r.in_service: G.add_edge(r.from_bus, r.to_bus, branch=f'line_{r.name}')
for _,r in net.trafo.iterrows():
    if r.in_service: G.add_edge(r.hv_bus, r.lv_bus, branch=f'trafo_{r.name}')
print('base connected', nx.is_connected(G))
dis=[]
for out in limits['branch_id']:
    H=G.copy()
    # find edge by branch
    # edges added with attr branch; remove all edges with that branch? one edge each branch
    edges=[]
    for u,v,d in H.edges(data=True):
        if d.get('branch')==out: edges.append((u,v))
    H.remove_edges_from(edges)
    if not nx.is_connected(H):
        dis.append(out)
print('disconnected by networkx', dis)
