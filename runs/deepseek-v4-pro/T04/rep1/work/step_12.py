import pandapower as pp, numpy as np
net = pp.from_json('network.json')
pp.rundcpp(net, check_connectivity=False)
ppc = net._ppc
print('internal keys', ppc['internal'].keys())
print('ref', ppc['internal']['ref'], type(ppc['internal']['ref']))
print('ppc bus order', ppc['bus'][:,0].astype(int))
print('net res_bus columns', net.res_bus.columns)
print(net.res_bus[['p_mw','q_mvar','va_degree','vm_pu']].head())
Bbus = ppc['internal']['Bbus'].toarray()
Bf = ppc['internal']['Bf'].toarray()
n = Bbus.shape[0]
ref = int(np.array(ppc['internal']['ref']).ravel()[0])
nonref = [i for i in range(n) if i != ref]
Bred = Bbus[np.ix_(nonref,nonref)]
Bf_nonref = Bf[:, nonref]
X = np.linalg.solve(Bred.T, Bf_nonref.T).T
H = np.zeros_like(Bf)
H[:, nonref] = X
P = net.res_bus.p_mw.values
print('sum P', P.sum())
flow = H @ P
print('flow first 10', flow[:10])
print('res_line', net.res_line.p_from_mw.values[:10])
print('diff lines', np.max(np.abs(flow[:33] - net.res_line.p_from_mw.values)))
print('diff trafo', np.max(np.abs(flow[33:] - net.res_trafo.p_hv_mw.values)))
print('flow trafo', flow[33:])
print('res trafo', net.res_trafo.p_hv_mw.values)
