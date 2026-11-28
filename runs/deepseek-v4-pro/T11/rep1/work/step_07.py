import pandapower as pp, networkx as nx, pandas as pd, numpy as np, copy
net=pp.from_json('network.json')
limits=pd.read_csv('limits.csv')
# Build branch list
branches=[]
for _,row in limits.iterrows():
    bid=row.branch_id
    if bid.startswith('line_'):
        typ='line'; idx=int(bid.split('_')[1])
        f=net.line.at[idx,'from_bus']; t=net.line.at[idx,'to_bus']
    else:
        typ='trafo'; idx=int(bid.split('_')[1])
        f=net.trafo.at[idx,'hv_bus']; t=net.trafo.at[idx,'lv_bus']
    branches.append((typ,idx,f,t,row.normal_mw,row.emergency_mw,row.branch_id))

# Build graph all in-service branches
G=nx.Graph()
G.add_nodes_from(net.bus.index)
for typ,idx,f,t,_,_,bid in branches:
    if typ=='line':
        if net.line.at[idx,'in_service']: G.add_edge(f,t,key=(typ,idx))
    else:
        if net.trafo.at[idx,'in_service']: G.add_edge(f,t,key=(typ,idx))
print('connected all?', nx.is_connected(G), 'nodes', G.number_of_nodes())
for typ,idx,f,t,norm,emerg,bid in branches:
    H=G.copy(); H.remove_edge(f,t)
    if not nx.is_connected(H):
        print('disconnecting', bid, f,t, 'components', list(nx.connected_components(H)))
