import sys; sys.path.insert(0,'.')
import numpy as np, pandapower as pp
from dcsolve import *
net, gens, lim, lp = load_case()
net2 = pp.from_json('network.json')
set_loads(net2,1.0); dispatch(net2, gens, 0.0)
pp.rundcpp(net2)
print(net2.res_bus[['p_mw']].T)
ppc=net2._ppc
print('ppc bus type', ppc['bus'][:,1].astype(int))
print('PD', np.round(ppc['bus'][:,2],2))
print('GS', ppc['bus'][:,4])
print('gen', ppc['gen'][:,0].astype(int), np.round(ppc['gen'][:,1],2))
# balance check with pandapower reported flows
f=ppc['branch'][:,0].astype(int); t=ppc['branch'][:,1].astype(int)
res = np.concatenate([net2.res_line.p_from_mw.values, net2.res_trafo.p_hv_mw.values])
bal=np.zeros(24)
for i,(ff,tt) in enumerate(zip(f,t)):
    bal[ff]-=res[i]; bal[tt]+=res[i]
print('balance from res', np.round(bal,2))
print('diff', np.round(bal - (-net2.res_bus.p_mw.values),2))
