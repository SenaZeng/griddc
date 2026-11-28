s = open('dcsolve.py').read()
s = s.replace("""    x = ppc['branch'][:,3].copy(); stat = ppc['branch'][:,10].astype(int).copy()""",
"""    x = ppc['branch'][:,3].copy(); stat = ppc['branch'][:,10].astype(int).copy()
    nline = len(net.line)
    taps = []
    for i, r in net.trafo.iterrows():
        tap = 1.0
        if pd.notna(r.tap_pos) and pd.notna(r.tap_step_percent):
            tap = 1.0 + r.tap_pos*r.tap_step_percent/100.0
        taps.append(tap)
    x[nline:] = x[nline:]*np.array(taps)""")
open('dcsolve.py','w').write(s)
import sys; sys.path.insert(0,'.')
import numpy as np, pandapower as pp
from dcsolve import *
net, gens, lim, lp = load_case()
for P in [0.0, 100.0, 400.0]:
    net2 = pp.from_json('network.json')
    set_loads(net2,1.0); dispatch(net2, gens, P)
    net2.load.loc[len(net2.load)] = [1, 0.0, 0.0, 0.0,0,0,0,0,0,0,True, None, 'wye', False,'n']
    # simpler: add dc load properly
    pp.create_load(net2, bus=1, p_mw=P, q_mvar=0, name='dc')
    # remove the bogus row created above if any
    pp.rundcpp(net2)
    inj = injections(net2, gens, P)
    m = dcmodel(net2)
    f1 = solve_flows(m, inj)
    res = np.concatenate([net2.res_line.p_from_mw.values, net2.res_trafo.p_hv_mw.values])
    print(P, 'flow diff', np.max(np.abs(f1-res)), 'ext_grid', net2.res_ext_grid.p_mw.values, 'busdiff', np.max(np.abs(-net2.res_bus.p_mw.values-inj)))
