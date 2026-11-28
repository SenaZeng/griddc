import sys; sys.path.insert(0,'.')
import numpy as np, pandapower as pp
from dcsolve import *
net, gens, lim, lp = load_case()
P=100.0
net2 = pp.from_json('network.json')
set_loads(net2,1.0); dispatch(net2, gens, P)
pp.create_load(net2, bus=1, p_mw=P, q_mvar=0, name='dc')
pp.rundcpp(net2)
inj = injections(net2, gens, P)
m = dcmodel(net2)
f1 = solve_flows(m, inj)
res = np.concatenate([net2.res_line.p_from_mw.values, net2.res_trafo.p_hv_mw.values])
d = f1-res
print('worst branches', np.argsort(-np.abs(d))[:6], np.round(d[np.argsort(-np.abs(d))[:6]],2))
print('busdiff per bus', np.round(-net2.res_bus.p_mw.values-inj,3))
print('my gains', np.round(inj[:13],3))
print('pand', np.round(-net2.res_bus.p_mw.values[:13],3))
print(net2.load.tail(3))
print(net2.res_bus.p_mw[1], net2.load.p_mw.sum())
