import pandapower as pp, numpy as np
net = pp.from_json('network.json')
pp.rundcpp(net, check_connectivity=False)
ppc = net._ppc
Bbus = ppc['internal']['Bbus'].toarray(); Bf = ppc['internal']['Bf'].toarray()
n=Bbus.shape[0]; ref=int(np.array(ppc['internal']['ref']).ravel()[0]); nonref=[i for i in range(n) if i!=ref]
Bred=Bbus[np.ix_(nonref,nonref)]; X=np.linalg.solve(Bred.T, Bf[:,nonref].T).T
H=np.zeros_like(Bf); H[:,nonref]=X
P=net.res_bus.p_mw.values
flow=H@P
print(np.max(np.abs(np.abs(flow[:33])-np.abs(net.res_line.p_from_mw.values))))
print(np.max(np.abs(np.abs(flow[33:])-np.abs(net.res_trafo.p_hv_mw.values))))
