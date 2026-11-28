import pandapower as pp, pandas as pd, networkx as nx
net=pp.from_json('network.json')
G=nx.Graph(); G.add_nodes_from(range(len(net.bus)))
for _,row in net.line.iterrows(): G.add_edge(int(row.from_bus),int(row.to_bus))
for _,row in net.trafo.iterrows(): G.add_edge(int(row.hv_bus),int(row.lv_bus))
print('degree bus6', G.degree(6))
print('edges bus6', list(G.edges(6)))
# line_9 from_bus to_bus
print(net.line.iloc[9][['name','from_bus','to_bus']])
