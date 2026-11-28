import pandapower as pp, networkx as nx
import pandas as pd
net=pp.from_json('network.json')
G=nx.MultiGraph()
G.add_nodes_from(net.bus.index)
for idx,row in net.line.iterrows():
    if row.in_service: G.add_edge(row.from_bus,row.to_bus,key=('line',idx))
for idx,row in net.trafo.iterrows():
    if row.in_service: G.add_edge(row.hv_bus,row.lv_bus,key=('trafo',idx))
limits=pd.read_csv('limits.csv')
skips=[]
for bid in limits.branch_id:
    if bid.startswith('line_'):
        idx=int(bid[5:]); u=net.line.at[idx,'from_bus']; v=net.line.at[idx,'to_bus']; key=('line',idx)
    else:
        idx=int(bid[6:]); u=net.trafo.at[idx,'hv_bus']; v=net.trafo.at[idx,'lv_bus']; key=('trafo',idx)
    H=G.copy()
    # remove one edge with specific key if exists
    removed=False
    for k in list(H.edges(keys=True)):
        if H.edges[k]['key']==key:
            H.remove_edge(*k); removed=True; break
    if not removed:
        print('edge not found', bid)
    if not nx.is_connected(H):
        skips.append(bid)
print('skips multigraph',skips)
