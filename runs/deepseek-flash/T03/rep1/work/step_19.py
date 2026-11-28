import sys; sys.path.insert(0,'.')
import numpy as np, pandapower as pp
from dcsolve import *
net, gens, lim, lp = load_case()
net2 = pp.from_json('network.json')
set_loads(net2,1.0); dispatch(net2, gens, 0.0)
pp.rundcpp(net2)
ppc = net2._ppc
base = ppc['baseMVA']
f=ppc['branch'][:,0].astype(int); t=ppc['branch'][:,1].astype(int)
x=ppc['branch'][:,3]; b=1/x
va=ppc['bus'][:,8]*np.pi/180
flow=b*(va[f]-va[t])*base
res = np.concatenate([net2.res_line.p_from_mw.values, net2.res_trafo.p_hv_mw.values])
print(np.round(np.c_[flow,res,flow-res],3))
print('BR_X', np.round(x,5))
print('rate', ppc['branch'][:5,5])
print('bus vn', ppc['bus'][:,9])
