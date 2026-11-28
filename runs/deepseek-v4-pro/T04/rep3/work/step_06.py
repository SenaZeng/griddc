import pandapower as pp
import pandas as pd
import numpy as np
import copy, networkx as nx

net = pp.from_json('network.json')
# list all branches and check in_service
print('line in service', net.line.in_service.all(), 'trafo in service', net.trafo.in_service.all())
print('branches count', len(net.line)+len(net.trafo))

def connectivity(net):
    G=nx.Graph()
    for b in net.bus.index: G.add_node(b)
    for _,l in net.line.iterrows():
        if l.in_service: G.add_edge(l.from_bus, l.to_bus, key=('line',_))
    for _,t in net.trafo.iterrows():
        if t.in_service: G.add_edge(t.hv_bus, t.lv_bus, key=('trafo',_))
    return nx.is_connected(G)

print('normal connected', connectivity(net))
disc=[]
for br_type, df in [('line',net.line),('trafo',net.trafo)]:
    for idx in df.index:
        net2 = copy.deepcopy(net)
        if br_type=='line':
            net2.line.at[idx,'in_service']=False
        else:
            net2.trafo.at[idx,'in_service']=False
        if not connectivity(net2):
            disc.append((br_type,idx))
print('disconnected contingencies', disc)
