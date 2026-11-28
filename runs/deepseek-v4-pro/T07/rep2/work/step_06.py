import pandapower as pp, pandas as pd, numpy as np
import json, os

net = pp.from_json('network.json')
gens = pd.read_csv('generators.csv')
limits = pd.read_csv('limits.csv')
profile = pd.read_csv('load_profile.csv')

D_base = net.load.p_mw.sum()
Pmax_total = gens.p_max_mw.sum()
print('D_base', D_base, 'Pmax_total', Pmax_total, 'alpha sum', gens.p_max_mw.sum()/Pmax_total)

# prepare function to set case and run dc
def run_case(h, Pdc):
    # work on fresh copy? Or reconstruct injections each time
    n = pp.from_json('network.json')
    n.gen = n.gen.drop(n.gen.index)
    n.sgen = n.sgen.drop(n.sgen.index)
    n.ext_grid['p_mw'] = 0.0
    # set original loads (scale by h)
    # keep original load table but set p_mw
    n.load['p_mw'] = n.load['p_mw'] * h
    n.load['q_mvar'] = n.load['q_mvar'] * h  # q not used
    # data center load at bus 6
    if Pdc != 0:
        pp.create_load(n, bus=6, p_mw=Pdc, q_mvar=0, name='dc')
    # generation rule A
    total_load = D_base * h + Pdc
    for _, g in gens.iterrows():
        p = g.p_max_mw / Pmax_total * total_load
        pp.create_sgen(n, bus=int(g.bus), p_mw=p, q_mvar=0, name=str(g.gen_id))
    pp.rundcpp(n, trafo_model='pi')  # default? let's just call
    return n

n0 = run_case(1.0, 0.0)
print('converged?', n0.converged)
print('res_ext_grid', n0.res_ext_grid)
print('res_line first 5:')
print(n0.res_line[['p_from_mw','p_to_mw','pl_mw']].head())
print('p_from and p_to sums', n0.res_line.p_from_mw.sum(), n0.res_line.p_to_mw.sum())
print('res_trafo')
print(n0.res_trafo[['p_hv_mw','p_lv_mw','pl_mw']])

n1 = run_case(0.0, 1.0)
print('delta ext', n1.res_ext_grid)
print('delta line first')
print(n1.res_line[['p_from_mw','p_to_mw','pl_mw']].head())
print('delta sums', n1.res_line.p_from_mw.sum(), n1.res_line.p_to_mw.sum())
print(n1.res_trafo[['p_hv_mw','p_lv_mw','pl_mw']])
