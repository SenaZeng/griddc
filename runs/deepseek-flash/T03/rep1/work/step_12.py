import pandapower as pp, numpy as np, pandas as pd
net = pp.from_json('network.json')
pp.rundcpp(net)
ppc = net._ppc
base = ppc['baseMVA']
f = ppc['branch'][:,0].astype(int); t = ppc['branch'][:,1].astype(int)
x = ppc['branch'][:,3]; stat = ppc['branch'][:,10].astype(int)
b = stat/x
n = len(ppc['bus'])
nb = 24
Pbus = -ppc['bus'][:,2] - ppc['bus'][:,4]   # injection pu (load negative)
print('sum Pbus', Pbus.sum())
Cf = np.zeros((len(x), n)); Ct = np.zeros((len(x), n))
for i,(ff,tt) in enumerate(zip(f,t)):
    Cf[i,ff]=1; Ct[i,tt]=1
A = Cf - Ct
Bbus = A.T @ np.diag(b) @ A
ref = 12
idx = [i for i in range(n) if i!=ref]
theta = np.zeros(n)
theta[idx] = np.linalg.solve(Bbus[np.ix_(idx,idx)], Pbus[idx])
flow = b*(A@theta)*base
print(np.max(np.abs(theta - ppc['bus'][:,8]*np.pi/180)))
res = np.concatenate([net.res_line.pl_mw.values, net.res_trafo.pl_mw.values])
print(np.max(np.abs(flow-res)))
