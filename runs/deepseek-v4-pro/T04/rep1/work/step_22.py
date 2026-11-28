import pandapower as pp, numpy as np

def compute_H(net):
    ppc=net._ppc
    Bbus=ppc['internal']['Bbus'].toarray(); Bf=ppc['internal']['Bf'].toarray()
    n=Bbus.shape[0]
    ref=int(np.array(ppc['internal']['ref']).ravel()[0])
    nonref=[i for i in range(n) if i!=ref]
    Bred=Bbus[np.ix_(nonref,nonref)]
    X=np.linalg.solve(Bred.T, Bf[:,nonref].T).T
    H=np.zeros((Bf.shape[0], n)); H[:,nonref]=X
    # map rows to ids
    orig_ids=[]
    for i in net.line.index: orig_ids.append(f'line_{i}')
    for i in net.trafo.index: orig_ids.append(f'trafo_{i}')
    orig_ids=np.array(orig_ids)
    branch_is=ppc['internal']['branch_is'].astype(bool)
    row_ids=orig_ids[branch_is]
    return H, row_ids, ref

net=pp.from_json('network.json')
net.line.loc[0,'in_service']=False
pp.rundcpp(net, check_connectivity=False)
H, row_ids, ref = compute_H(net)
P=net.res_bus.p_mw.values
flow=H@P
# Build dict res flows
res_flow={}
for i in net.line.index:
    res_flow[f'line_{i}']=net.res_line.at[i,'p_from_mw']
for i in net.trafo.index:
    res_flow[f'trafo_{i}']=net.res_trafo.at[i,'p_hv_mw']
maxerr=0; bad=[]
for r, bid in enumerate(row_ids):
    err=abs(abs(flow[r])-abs(res_flow[bid]))
    if err>1e-6: bad.append((bid, flow[r], res_flow[bid], err))
    maxerr=max(maxerr, err)
print('maxerr', maxerr, 'bad count', len(bad))
print('bad first', bad[:10])
print('row_ids', row_ids)
