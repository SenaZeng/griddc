import pandapower as pp
import pandas as pd
import numpy as np

net = pp.from_json('network.json')
# read tables
gen_df = pd.read_csv('generators.csv')
limits_df = pd.read_csv('limits.csv')
load_df = pd.read_csv('load_profile.csv')

D = float(net.load.p_mw.sum())
C = float(gen_df.p_max_mw.sum())
print('D', D, 'C', C)
# Verify generator table matches net gen/sgen
print('gen rows', len(net.gen), 'sgen rows', len(net.sgen), 'ext_grid rows', len(net.ext_grid))
print('gen_df count', gen_df.gen_id.value_counts().to_dict())
print('total p_max by type', gen_df.groupby(gen_df.gen_id.str.split('_').str[0]).p_max_mw.sum())

def set_case(P, outage=None):
    # fresh net
    n = pp.from_json('network.json')
    h = 1.0
    # base loads
    base_load = n.load.p_mw.copy()
    n.load.p_mw = base_load * h
    # add data center at bus 1
    n.load.loc[n.load.bus == 1, 'p_mw'] += P
    alpha = (D + P) / C
    # set generators table values
    # map by component and index
    for comp, idx in [('gen', None), ('sgen', None), ('ext_grid', None)]:
        pass
    for i, row in gen_df.iterrows():
        comp, _, idxs = row.gen_id.partition('_')
        idx = int(idxs)
        pmax = row.p_max_mw
        p = pmax * alpha
        if comp == 'gen':
            n.gen.at[idx, 'p_mw'] = p
        elif comp == 'sgen':
            n.sgen.at[idx, 'p_mw'] = p
        elif comp == 'ext':
            # ext_grid has no p_mw; but can set max_p_mw? no, output determined by slack.
            # However we might want to include as gen? We'll leave.
            n.ext_grid.at[idx, 'max_p_mw'] = pmax  # not used by PF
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

n0 = set_case(0.0)
print('converged', n0.converged)
print('res_ext_grid', n0.res_ext_grid.to_string())
print('sum gen set', n0.gen.p_mw.sum(), 'sum sgen set', n0.sgen.p_mw.sum(), 'sum load', n0.load.p_mw.sum())
print('ext p', n0.res_ext_grid.p_mw.sum())
# Compare ext p to expected
alpha0 = D/C
print('expected ext p', 197.0*alpha0)
print('res_line p_from_mw head')
print(n0.res_line[['p_from_mw','p_to_mw']].head(12).to_string())
print('res_trafo p_hv_mw/p_lv_mw')
print(n0.res_trafo[['p_hv_mw','p_lv_mw']].to_string())
