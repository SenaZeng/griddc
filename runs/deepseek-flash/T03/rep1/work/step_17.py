s = open('dcsolve.py').read()
s = s.replace("idx = int(gid.split('_')[1]); rows.append(('ext_grid'", "idx = int(gid.split('_')[-1]); rows.append(('ext_grid'")
open('dcsolve.py','w').write(s)
import sys; sys.path.insert(0,'.')
import numpy as np, pandapower as pp
from dcsolve import *
net, gens, lim, lp = load_case()
for P in [0.0, 100.0]:
    net2 = pp.from_json('network.json')
    set_loads(net2, 1.0)
    fac = dispatch(net2, gens, P)
    pp.rundcpp(net2)
    inj = injections(net2, gens, P)
    print('P=',P,'fac',fac,'sum inj',inj.sum(), 'ext_grid res', net2.res_ext_grid.p_mw.values, 'target', 197*fac)
    m = dcmodel(net2)
    f1 = solve_flows(m, inj)
    res = np.concatenate([net2.res_line.p_from_mw.values, net2.res_trafo.p_from_mw.values])
    print('max abs flow diff', np.max(np.abs(f1-res)))
    print('res_bus inj vs mine', np.max(np.abs(-net2.res_bus.p_mw.values - inj)))
