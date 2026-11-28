import pandapower as pp, numpy as np, networkx as nx, pandas as pd, time

net0 = pp.from_json('network.json')
# original branch list
orig_branches=[]
for i in net0.line.index:
    orig_branches.append({'id':f'line_{i}','f':int(net0.line.at[i,'from_bus']),'t':int(net0.line.at[i,'to_bus'])})
for i in net0.trafo.index:
    orig_branches.append({'id':f'trafo_{i}','f':int(net0.trafo.at[i,'hv_bus']),'t':int(net0.trafo.at[i,'lv_bus'])})
print(len(orig_branches))
# Check vs ppc base branch
net=pp.from_json('network.json'); pp.rundcpp(net, check_connectivity=False)
ppc=net._ppc
for r in range(ppc['branch'].shape[0]):
    f=int(ppc['branch'][r,0]); t=int(ppc['branch'][r,1]); bid=orig_branches[r]['id']
    if f!=orig_branches[r]['f'] or t!=orig_branches[r]['t']:
        print('MISMATCH', r, bid, f,t, orig_branches[r])
print('base branch order OK')

# connectivity for each outage
G=nx.MultiGraph()
for idx,b in enumerate(orig_branches):
    G.add_edge(b['f'], b['t'], key=idx)
print('base connected', nx.is_connected(G))
disconnected=[]
for idx,b in enumerate(orig_branches):
    H=nx.MultiGraph()
    H.add_nodes_from(G.nodes())
    for j,bb in enumerate(orig_branches):
        if j==idx: continue
        H.add_edge(bb['f'], bb['t'], key=j)
    if not nx.is_connected(H):
        disconnected.append((idx,b['id']))
print('disconnected outages', disconnected)
