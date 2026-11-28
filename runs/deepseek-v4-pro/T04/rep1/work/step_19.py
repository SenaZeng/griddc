import pandapower as pp, numpy as np
net=pp.from_json('network.json')
net.line.loc[0,'in_service']=False
pp.rundcpp(net, check_connectivity=False)
ppc=net._ppc
Bbus=ppc['internal']['Bbus'].toarray(); Bf=ppc['internal']['Bf'].toarray()
print('Bf row0', Bf[0])
print('Bbus[0,1]', Bbus[0,1], 'base was? base for line0 maybe -71.94')
print('Bf row1', Bf[1])
# compute H
n=Bbus.shape[0]; ref=int(np.array(ppc['internal']['ref']).ravel()[0]); nonref=[i for i in range(n) if i!=ref]
Bred=Bbus[np.ix_(nonref,nonref)]
X=np.linalg.solve(Bred.T, Bf[:,nonref].T).T
H=np.zeros_like(Bf); H[:,nonref]=X
P=net.res_bus.p_mw.values
flow=H@P
print('P', P)
print('flow[1:6]', flow[1:6])
print('res_line p_from 1..5', net.res_line.p_from_mw.values[1:6])
print('flow[0]', flow[0], 'res line0', net.res_line.p_from_mw.values[0])
for i in range(1,33):
    print(i, flow[i], net.res_line.p_from_mw.values[i], abs(abs(flow[i])-abs(net.res_line.p_from_mw.values[i])))
