import pandapower as pp
import pandas as pd, numpy as np, networkx as nx

net = pp.from_json('network.json')
limits = pd.read_csv('limits.csv')

MG = nx.MultiGraph()
MG.add_nodes_from(net.bus.index.tolist())
for i,row in net.line.iterrows():
    if row.in_service:
        MG.add_edge(int(row.from_bus), int(row.to_bus), key=('line',i))
for i,row in net.trafo.iterrows():
    if row.in_service:
        MG.add_edge(int(row.hv_bus), int(row.lv_bus), key=('trafo',i))

connected=[]
for b in limits.branch_id.tolist():
    typ, idx = b.split('_')[0], int(b.split('_')[1])
    MG2=MG.copy()
    MG2.remove_edge(*MG2.edges(keys=True).__iter__().__next__()[:2], key=None) if False else None
    if typ=='line':
        u=int(net.line.at[idx,'from_bus']); v=int(net.line.at[idx,'to_bus'])
    else:
        u=int(net.trafo.at[idx,'hv_bus']); v=int(net.trafo.at[idx,'lv_bus'])
    # Remove the specific edge by key
    try:
        MG2.remove_edge(u,v,key=(typ,idx))
    except Exception as e:
        print('remove error', b, e)
    connected.append(nx.is_connected(MG2))
print(list(zip(limits.branch_id.tolist(), connected)))
print('disconnected outages:', [b for b,c in zip(limits.branch_id,connected) if not c])
