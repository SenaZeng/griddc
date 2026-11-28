import pandapower as pp
import pandas as pd, numpy as np
net = pp.from_json('network.json')
gens = pd.read_csv('generators.csv')
S = gens.p_max_mw.sum()
B = net.load.p_mw.sum()
load_p = net.load.p_mw.copy()

def run_A(X, h, dc):
    n = pp.from_json('network.json')
    for idx in n.load.index:
        n.load.at[idx,'p_mw'] = load_p[idx]*h
    if dc:
        pp.create_load(n, 22, p_mw=dc, q_mvar=0)
    for idx in n.gen.index:
        p = gens.loc[gens.gen_id==f'gen_{idx}','p_max_mw'].iloc[0]
        n.gen.at[idx,'p_mw'] = p/S*X
    for idx in n.sgen.index:
        p = gens.loc[gens.gen_id==f'sgen_{idx}','p_max_mw'].iloc[0]
        n.sgen.at[idx,'p_mw'] = p/S*X
    pp.create_sgen(n, 12, p_mw=197.0/S*X, q_mvar=0)
    pp.rundcpp(n, trafo_model='pi', init='flat')
    return n.res_line.p_from_mw.values, n.res_trafo.p_hv_mw.values, n.res_ext_grid.p_mw.values

def run_B(X, h, dc):
    n = pp.from_json('network.json')
    for idx in n.load.index:
        n.load.at[idx,'p_mw'] = load_p[idx]*h
    if dc:
        pp.create_load(n, 22, p_mw=dc, q_mvar=0)
    total_sched = 0.0
    for idx in n.gen.index:
        p = gens.loc[gens.gen_id==f'gen_{idx}','p_max_mw'].iloc[0]
        n.gen.at[idx,'p_mw'] = p/S*X
        total_sched += p/S*X
    for idx in n.sgen.index:
        p = gens.loc[gens.gen_id==f'sgen_{idx}','p_max_mw'].iloc[0]
        n.sgen.at[idx,'p_mw'] = p/S*X
        total_sched += p/S*X
    # no ext_grid share sgen; slack will pick up 197/S*X
    pp.rundcpp(n, trafo_model='pi', init='flat')
    return n.res_line.p_from_mw.values, n.res_trafo.p_hv_mw.values, n.res_ext_grid.p_mw.values

for X,h,dc in [(B,1,0),(B+1,1,1),(B+100,0.9,100)]:
    lA,tA,eA = run_A(X,h,dc)
    lB,tB,eB = run_B(X,h,dc)
    print('X,h,dc',X,h,dc)
    print('line diff max', np.max(np.abs(lA-lB)))
    print('trafo diff max', np.max(np.abs(tA-tB)))
    print('ext A', eA, 'ext B', eB)
