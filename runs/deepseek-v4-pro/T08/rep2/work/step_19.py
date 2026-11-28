import pandapower as pp, pandas as pd, numpy as np
net = pp.from_json('network.json')
gens = pd.read_csv('generators.csv')
S = gens.p_max_mw.sum(); B = net.load.p_mw.sum(); load_p = net.load.p_mw.copy()

def run_B(X,h,dc):
    n=pp.from_json('network.json')
    for idx in n.load.index: n.load.at[idx,'p_mw']=load_p[idx]*h
    if dc: pp.create_load(n,22,p_mw=dc,q_mvar=0)
    for idx in n.gen.index:
        p=gens.loc[gens.gen_id==f'gen_{idx}','p_max_mw'].iloc[0]; n.gen.at[idx,'p_mw']=p/S*X
    for idx in n.sgen.index:
        p=gens.loc[gens.gen_id==f'sgen_{idx}','p_max_mw'].iloc[0]; n.sgen.at[idx,'p_mw']=p/S*X
    pp.rundcpp(n,trafo_model='pi',init='flat')
    return n
n0=run_B(B,1,0); n1=run_B(B+1,1,1)
coeffs=np.load('coeffs.npz')
print('line F0 diff', np.max(np.abs(n0.res_line.p_from_mw.values - coeffs['F0_line'])))
print('line s diff', np.max(np.abs((n1.res_line.p_from_mw.values-n0.res_line.p_from_mw.values)-coeffs['s_line'])))
print('trafo F0 diff', np.max(np.abs(n0.res_trafo.p_hv_mw.values - coeffs['F0_trafo'])))
print('trafo s diff', np.max(np.abs((n1.res_trafo.p_hv_mw.values-n0.res_trafo.p_hv_mw.values)-coeffs['s_trafo'])))
