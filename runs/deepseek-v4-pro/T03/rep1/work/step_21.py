import pandapower as pp, pandas as pd, networkx as nx
net=pp.from_json('network.json')
lim_df=pd.read_csv('limits.csv')
G=nx.Graph(); G.add_nodes_from(net.bus.index)
edges=[]
for idx,row in net.line.iterrows():
    G.add_edge(int(row.from_bus),int(row.to_bus), key=('line',idx)); edges.append(('line',idx,int(row.from_bus),int(row.to_bus)))
for idx,row in net.trafo.iterrows():
    G.add_edge(int(row.hv_bus),int(row.lv_bus), key=('trafo',idx)); edges.append(('trafo',idx,int(row.hv_bus),int(row.lv_bus)))
print('base connected', nx.is_connected(G))
for e in edges:
    G2=G.copy(); G2.remove_edge(e[2],e[3])  # may remove only one edge; but if parallel, networkx remove_edge removes one? Actually graph edge key? We didn't use multigraph, so parallel edges collapsed!
    # We need MultiGraph for parallel lines. Let's redo.
print('Need MultiGraph')
G=nx.MultiGraph(); G.add_nodes_from(net.bus.index)
for idx,row in net.line.iterrows():
    G.add_edge(int(row.from_bus),int(row.to_bus), key=('line',idx))
for idx,row in net.trafo.iterrows():
    G.add_edge(int(row.hv_bus),int(row.lv_bus), key=('trafo',idx))
for btyp,idx in [('line',i) for i in range(len(net.line))]+[('trafo',i) for i in range(len(net.trafo))]:
    G2=G.copy()
    # remove only specified edge with key
    for u,v,k in list(G2.edges(keys=True)):
        if k==(btyp,idx):
            G2.remove_edge(u,v,key=k)
            break
    if not nx.is_connected(G2):
        print('disconnect:', btyp, idx, 'components', list(nx.connected_components(G2)))
