import networkx as nx, pandapower as pp
import pandas as pd
net=pp.from_json('network.json')
G=nx.Graph()
for _,r in net.line.iterrows():
    G.add_edge(int(r.from_bus), int(r.to_bus))
for _,r in net.trafo.iterrows():
    G.add_edge(int(r.hv_bus), int(r.lv_bus))
print('connected base', nx.is_connected(G))
bridges=[]
for e in list(G.edges()):
    H=G.copy(); H.remove_edge(*e)
    if not nx.is_connected(H):
        bridges.append(e)
print('bridges', bridges)
print('n branches', len(net.line)+len(net.trafo))
# map branch ids to edge
for idx,(f,t) in enumerate([(int(r.from_bus),int(r.to_bus)) for _,r in net.line.iterrows()]+[(int(r.hv_bus),int(r.lv_bus)) for _,r in net.trafo.iterrows()]):
    if (f,t) in bridges or (t,f) in bridges:
        print('bridge branch idx', idx, f,t)