import pandapower as pp, numpy as np, pandas as pd, networkx as nx, copy, json
net = pp.from_json('network.json')

gens = pd.read_csv('generators.csv')
limits = pd.read_csv('limits.csv')
print(gens)
print(limits)

# connectivity check
def connected(net, skip=None):
    G=nx.Graph()
    G.add_nodes_from(net.bus.index)
    for i,r in net.line.iterrows():
        if skip==('line',i): continue
        G.add_edge(r.from_bus,r.to_bus)
    for i,r in net.trafo.iterrows():
        if skip==('trafo',i): continue
        G.add_edge(r.hv_bus,r.lv_bus)
    return nx.is_connected(G)

print(connected(net))
for i in net.line.index:
    if not connected(net,('line',i)): print('line bridge',i)
for i in net.trafo.index:
    if not connected(net,('trafo',i)): print('trafo bridge',i)
