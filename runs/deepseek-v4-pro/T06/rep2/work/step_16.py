import pandapower as pp, networkx as nx, pandas as pd, warnings
warnings.filterwarnings('ignore')
net=pp.from_json('network.json')
MG=nx.MultiGraph(); MG.add_nodes_from(range(len(net.bus)))
for i in range(len(net.line)):
    MG.add_edge(int(net.line.from_bus.iloc[i]), int(net.line.to_bus.iloc[i]), key=('line',i))
for j in range(len(net.trafo)):
    MG.add_edge(int(net.trafo.hv_bus.iloc[j]), int(net.trafo.lv_bus.iloc[j]), key=('trafo',j))
skips=[]
for i in range(len(net.line)):
    G=MG.copy(); u=int(net.line.from_bus.iloc[i]); v=int(net.line.to_bus.iloc[i])
    if G.has_edge(u,v,key=('line',i)): G.remove_edge(u,v,key=('line',i))
    if not nx.is_connected(G): skips.append(f'line_{i}')
for j in range(len(net.trafo)):
    G=MG.copy(); u=int(net.trafo.hv_bus.iloc[j]); v=int(net.trafo.lv_bus.iloc[j])
    if G.has_edge(u,v,key=('trafo',j)): G.remove_edge(u,v,key=('trafo',j))
    if not nx.is_connected(G): skips.append(f'trafo_{j}')
print('skipped outages:', skips)
