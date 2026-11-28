import sys; sys.path.insert(0,'.')
import numpy as np, pandapower as pp
from dcsolve import *
net, gens, lim, lp = load_case()
for P in [0.0, 100.0, 400.0, 550.0]:
    net2 = pp.from_json('network.json')
    set_loads(net2,1.0); dispatch(net2, gens, P)
    pp.create_load(net2, bus=1, p_mw=P, q_mvar=0, name='dc')
    pp.rundcpp(net2)
    inj = injections(net2, gens, P)
    m = dcmodel(net2)
    f1 = solve_flows(m, inj)
    res = np.concatenate([net2.res_line.p_from_mw.values, net2.res_trafo.p_hv_mw.values])
    print(P, 'flow diff', np.max(np.abs(f1-res)), 'ext_grid', round(net2.res_ext_grid.p_mw.values[0],3), 'should', round(197*(2853.99+P)/3405,3), 'busdiff', np.max(np.abs(-net2.res_bus.p_mw.values-inj)))
