import sys; sys.path.insert(0,'.')
import numpy as np, pandapower as pp
from dcsolve import *
net, gens, lim, lp = load_case()
print(net.res_trafo.columns.tolist())
for P in [0.0, 100.0, 400.0]:
    net2 = pp.from_json('network.json')
    set_loads(net2, 1.0)
    fac = dispatch(net2, gens, P)
    pp.rundcpp(net2)
    inj = injections(net2, gens, P)
    m = dcmodel(net2)
    f1 = solve_flows(m, inj)
    rc = 'p_hv_mw' if 'p_hv_mw' in net2.res_trafo.columns else net2.res_trafo.columns[0]
    res = np.concatenate([net2.res_line.p_from_mw.values, net2.res_trafo[rc].values])
    print(P, 'flow diff', np.max(np.abs(f1-res)), 'bus inj diff', np.max(np.abs(-net2.res_bus.p_mw.values - inj)))
    print('line max flow', np.max(np.abs(f1[:33])), 'trafo flows', np.round(f1[33:],2), np.round(res[33:],2))
