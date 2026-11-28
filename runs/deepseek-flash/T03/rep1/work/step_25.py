import sys; sys.path.insert(0,'.')
import numpy as np, pandapower as pp
from dcsolve import *
net, gens, lim, lp = load_case()
P=100.0
net2 = pp.from_json('network.json')
set_loads(net2,1.0); dispatch(net2, gens, P)
pp.create_load(net2, bus=1, p_mw=P, q_mvar=0, name='dc')
pp.rundcpp(net2)
inj = injections(net2, gens, P, add_dc=False)
print('sum inj', inj.sum())
print('mine', np.round(inj,3))
print('pand', np.round(-net2.res_bus.p_mw.values,3))
print('loads', np.round(net2.load.groupby('bus').p_mw.sum().values,3), net2.load.p_mw.sum())
print('gens p', np.round(net2.gen.p_mw.values,3), np.round(net2.sgen.p_mw.values,3), net2.ext_grid.p_mw.values)
