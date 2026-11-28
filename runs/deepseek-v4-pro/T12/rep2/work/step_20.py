import pandapower as pp, networkx as nx
net=pp.from_json('network.json')
G=nx.Graph(); G.add_nodes_from(net.bus.index)
for idx,row in net.line.iterrows():
    if row.in_service: G.add_edge(row.from_bus,row.to_bus)
for idx,row in net.trafo.iterrows():
    if row.in_service: G.add_edge(row.hv_bus,row.lv_bus)
print('base connected',nx.is_connected(G),'components',nx.number_connected_components(G))
# list disconnected outages
disc=[]
for typ in ['line','trafo']:
    df=net.line if typ=='line' else net.trafo
    for idx in df.index:
        G2=nx.Graph(); G2.add_nodes_from(net.bus.index)
        for i2,row in net.line.iterrows():
            if row.in_service and not (typ=='line' and i2==idx): G2.add_edge(row.from_bus,row.to_bus)
        for i2,row in net.trafo.iterrows():
            if row.in_service and not (typ=='trafo' and i2==idx): G2.add_edge(row.hv_bus,row.lv_bus)
        if not nx.is_connected(G2): disc.append((typ,idx))
print('disconnected outages',disc)