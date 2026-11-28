import pandapower as pp, numpy as np
def get_H(net):
    ppc = net._ppc
    Bbus = ppc['internal']['Bbus'].toarray(); Bf = ppc['internal']['Bf'].toarray()
    n=Bbus.shape[0]; ref=int(np.array(ppc['internal']['ref']).ravel()[0]); nonref=[i for i in range(n) if i!=ref]
    Bred=Bbus[np.ix_(nonref,nonref)]
    X=np.linalg.solve(Bred.T, Bf[:,nonref].T).T
    H=np.zeros_like(Bf); H[:,nonref]=X
    return H, ref

net=pp.from_json('network.json')
net.line.loc[0,'in_service']=False
pp.rundcpp(net, check_connectivity=False)
print('success', net._ppc['success'])
H, ref = get_H(net)
P=net.res_bus.p_mw.values
flow=H@P
# Compare remaining lines (excluding 0) and trafos: note branch rows still all 38 but branch 0 out flow should 0 or nan? res_line row exists maybe 0.
print('sum P', P.sum())
print('flow line0', flow[0], 'res line0', net.res_line.loc[0,'p_from_mw'])
print('max abs diff lines 1..32', np.max(np.abs(np.abs(flow[1:33])-np.abs(net.res_line.p_from_mw.values[1:33]))))
print('max abs diff trafos', np.max(np.abs(np.abs(flow[33:])-np.abs(net.res_trafo.p_hv_mw.values))))
