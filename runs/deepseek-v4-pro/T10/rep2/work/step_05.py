import pandapower as pp
import pandas as pd
import numpy as np
import copy, json, os

net = pp.from_json('network.json')
gens = pd.read_csv('generators.csv')
limits = pd.read_csv('limits.csv')
loads_orig = net.load.p_mw.copy()
B = loads_orig.sum()
total_cap = gens.p_max_mw.sum()
print('B', B, 'total_cap', total_cap)

def set_dispatch(net, S):
    # set all generating units according to rule A; ext_grid too
    for idx, row in gens.iterrows():
        p = row.p_max_mw * S / total_cap
        gid = row.gen_id
        if gid.startswith('gen_'):
            i = int(gid.split('_')[1])
            net.gen.at[i, 'p_mw'] = p
        elif gid.startswith('sgen_'):
            i = int(gid.split('_')[1])
            net.sgen.at[i, 'p_mw'] = p
        elif gid.startswith('ext_grid_'):
            i = int(gid.split('_')[1])
            net.ext_grid.at[i, 'p_mw'] = p
        else:
            raise ValueError(gid)

def zero_load(net):
    net.load.p_mw = 0.0
    net.load.q_mvar = 0.0

# Background base: original loads, no DC
net_bg = copy.deepcopy(net)
set_dispatch(net_bg, B)
# ensure load p sum equals B
print('bg gen sum', net_bg.gen.p_mw.sum()+net_bg.sgen.p_mw.sum()+net_bg.ext_grid.p_mw.sum(), 'load sum', net_bg.load.p_mw.sum())
pp.rundcpp(net_bg, trafo_model='pi', check_connectivity=False)
print('bg converged', net_bg.converged)

# DC base: zero load, add 1 MW load at bus 6
net_dc = copy.deepcopy(net)
set_dispatch(net_dc, 1.0)
zero_load(net_dc)
# add load at bus 6
pp.create_load(net_dc, bus=6, p_mw=1.0, q_mvar=0.0)
# need set dispatch again? create_load doesn't affect gens
print('dc gen sum', net_dc.gen.p_mw.sum()+net_dc.sgen.p_mw.sum()+net_dc.ext_grid.p_mw.sum(), 'load sum', net_dc.load.p_mw.sum())
pp.rundcpp(net_dc, trafo_model='pi', check_connectivity=False)
print('dc converged', net_dc.converged)

# collect flows
res_bg = net_bg.res_line
res_dc = net_dc.res_line
print('line p_from and p_to compare first few')
print(res_bg[['p_from_mw','p_to_mw']].head())
print(res_dc[['p_from_mw','p_to_mw']].head())
# trafo
print('trafo cols', net_bg.res_trafo.columns.tolist())
print(net_bg.res_trafo[['p_hv_mw','p_lv_mw']].head())
print(net_dc.res_trafo[['p_hv_mw','p_lv_mw']].head())
