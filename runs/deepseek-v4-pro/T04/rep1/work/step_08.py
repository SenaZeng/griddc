import pandapower as pp, numpy as np
net = pp.from_json('network.json')
pp.rundcpp(net, check_connectivity=True)
ppc = net._ppc
baseMVA = ppc['baseMVA']
Bbus = ppc['internal']['Bbus'].toarray()
Bf = ppc['internal']['Bf'].toarray()
Pbusinj = ppc['internal']['Pbusinj'].copy()
print('Pbusinj MW', Pbusinj*baseMVA)
# Solve with ref angle zero: we need know ref bus index in ppc. ppc['internal']['ref'] maybe
print('ref', ppc['internal']['ref'])
ref = ppc['internal']['ref']
# remove ref row/col
n = Bbus.shape[0]
nonref = [i for i in range(n) if i != ref]
Bred = Bbus[np.ix_(nonref, nonref)]
Pred = Pbusinj[nonref]
va_red = np.linalg.solve(Bred, Pred)
va = np.zeros(n)
va[nonref] = va_red
print('va', va)
Pfinj_pu = Bf @ va
Pfinj_mw = Pfinj_pu * baseMVA
print('computed line p_from_mw first', Pfinj_mw[:5])
print('res_line p_from_mw', net.res_line.p_from_mw.values[:10])
print('res_trafo p_hv_mw', net.res_trafo.p_hv_mw.values)
# Compare all branches: line_0..line_32 then trafo_0..trafo_4 likely same order
print('max diff lines', np.max(np.abs(Pfinj_mw[:33] - net.res_line.p_from_mw.values)))
print('max diff trafos', np.max(np.abs(Pfinj_mw[33:38] - net.res_trafo.p_hv_mw.values)))
print('Pfinj last', Pfinj_mw[33:])
