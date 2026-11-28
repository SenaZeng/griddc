import pandapower as pp
import pandas as pd
import numpy as np

gen_df = pd.read_csv('generators.csv')
limits_df = pd.read_csv('limits.csv')
D = 2853.99 # wait compute fresh

def set_case(P, outage=None):
    n = pp.from_json('network.json')
    # compute D inside fresh? but global D fine
    # base loads already h=1. Use n.load.p_mw as base (same).
    n.load.loc[n.load.bus == 1, 'p_mw'] += P
    alpha = (D + P) / C
    for i, row in gen_df.iterrows():
        comp, _, idxs = row.gen_id.partition('_')
        # comp is gen/sgen/ext; rest idx
        idx = int(idxs)
        p = row.p_max_mw * alpha
        if comp == 'gen':
            n.gen.at[idx, 'p_mw'] = p
        elif comp == 'sgen':
            n.sgen.at[idx, 'p_mw'] = p
        elif comp == 'ext':
            # no p_mw; set max/min maybe not needed
            n.ext_grid.at[idx, 'max_p_mw'] = row.p_max_mw
            n.ext_grid.at[idx, 'min_p_mw'] = 0.0
    if outage is not None:
        comp, _, idxs = outage.partition('_')
        idx = int(idxs)
        if comp == 'line':
            n.line.at[idx, 'in_service'] = False
        elif comp == 'trafo':
            n.trafo.at[idx, 'in_service'] = False
    pp.rundcpp(n, init='flat')
    return n

n = pp.from_json('network.json')
D = float(n.load.p_mw.sum())
C = float(gen_df.p_max_mw.sum())
print('D', D, 'C', C)
n0 = set_case(0.0)
print('converged', n0.converged)
print('res_ext_grid')
print(n0.res_ext_grid.to_string())
print('sum gen', n0.gen.p_mw.sum(), 'sum sgen', n0.sgen.p_mw.sum(), 'sum load', n0.load.p_mw.sum())
print('ext p', n0.res_ext_grid.p_mw.sum())
alpha0 = D/C
print('expected ext p', 197.0*alpha0)
print('res_line head')
print(n0.res_line[['p_from_mw','p_to_mw']].head(12).to_string())
print('res_trafo')
print(n0.res_trafo[['p_hv_mw','p_lv_mw']].to_string())
