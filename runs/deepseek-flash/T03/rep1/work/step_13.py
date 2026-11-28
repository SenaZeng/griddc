import pandapower as pp, numpy as np, pandas as pd
net = pp.from_json('network.json')
pp.rundcpp(net)
ppc = net._ppc
base = ppc['baseMVA']
f = ppc['branch'][:,0].astype(int); t = ppc['branch'][:,1].astype(int)
x = ppc['branch'][:,3]; stat = ppc['branch'][:,10].astype(int)
b = stat/x
va = ppc['bus'][:,8]*np.pi/180
flow = b*(va[f]-va[t])*base
res = np.concatenate([net.res_line.pl_mw.values, net.res_trafo.pl_mw.values])
print(np.c_[flow, res][:12])
print(np.max(np.abs(flow-res)))
print('sum PD', ppc['bus'][:,2].sum(), 'sum gen p', ppc['gen'][:,1].sum()/base if abs(ppc['gen'][:,1]).max()>1e5 else ppc['gen'][:,1].sum())
print(ppc['bus'][:,2], ppc['bus'][:,3])
