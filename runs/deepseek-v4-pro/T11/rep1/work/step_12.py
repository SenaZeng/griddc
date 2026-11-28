import pandapower as pp
import pandas as pd, numpy as np, copy, time

net0=pp.from_json('network.json')
gen_df=pd.read_csv('generators.csv')
limits=pd.read_csv('limits.csv')
orig_load=net0.load.p_mw.copy()
total_pmax=gen_df.p_max_mw.sum()

def parse_id(s):
    parts=s.split('_')
    if parts[0]=='ext': return 'ext_grid', int(parts[2])
    return parts[0], int(parts[1])

def set_case(net, h, q):
    net.load['p_mw'] = h * orig_load.values
    mask = net.load.bus==6
    net.load.loc[mask, 'p_mw'] += q
    total_load = h * orig_load.sum() + q
    for _,row in gen_df.iterrows():
        p = row.p_max_mw / total_pmax * total_load
        typ,j = parse_id(row.gen_id)
        if typ=='gen': net.gen.at[j,'p_mw'] = p
        elif typ=='sgen': net.sgen.at[j,'p_mw'] = p
        elif typ=='ext_grid': net.ext_grid.at[j,'p_mw'] = p
    return net

def get_flows(net):
    return net.res_line['p_from_mw'].values.astype(float), net.res_trafo['p_hv_mw'].values.astype(float)

branches=[]
for _,row in limits.iterrows():
    bid=row.branch_id
    if bid.startswith('line_'): typ='line'; idx=int(bid.split('_')[1])
    else: typ='trafo'; idx=int(bid.split('_')[1])
    branches.append((typ,idx,bid))

n_lines=len(net0.line); n_trafos=len(net0.trafo)
base_norm_l=np.zeros(n_lines); base_norm_t=np.zeros(n_trafos); sens_norm_l=np.zeros(n_lines); sens_norm_t=np.zeros(n_trafos)
# normal
n=set_case(copy.deepcopy(net0),1.0,0.0); pp.rundcpp(n, trafo_model='t')
base_norm_l,base_norm_t=get_flows(n)
n=set_case(copy.deepcopy(net0),0.0,1.0); pp.rundcpp(n, trafo_model='t')
sens_norm_l,sens_norm_t=get_flows(n)
base_n1_l=np.zeros((len(branches), n_lines)); base_n1_t=np.zeros((len(branches), n_trafos))
sens_n1_l=np.zeros((len(branches), n_lines)); sens_n1_t=np.zeros((len(branches), n_trafos))
valid=np.ones(len(branches), dtype=bool)
skip_bids={'line_9'}
for k,(typ,idx,bid) in enumerate(branches):
    if bid in skip_bids: valid[k]=False; continue
    lo=idx if typ=='line' else None; to=idx if typ=='trafo' else None
    n1=copy.deepcopy(net0)
    if lo is not None: n1.line.at[lo,'in_service']=False
    if to is not None: n1.trafo.at[to,'in_service']=False
    nb=set_case(copy.deepcopy(n1),1.0,0.0); pp.rundcpp(nb, trafo_model='t')
    lf,tf=get_flows(nb); base_n1_l[k]=lf; base_n1_t[k]=tf
    ns=set_case(copy.deepcopy(n1),0.0,1.0); pp.rundcpp(ns, trafo_model='t')
    lf,tf=get_flows(ns); sens_n1_l[k]=lf; sens_n1_t[k]=tf
print('done computing default t')
np.savez('flow_coeffs_t.npz', base_norm_l=base_norm_l, base_norm_t=base_norm_t, sens_norm_l=sens_norm_l, sens_norm_t=sens_norm_t, base_n1_l=base_n1_l, base_n1_t=base_n1_t, sens_n1_l=sens_n1_l, sens_n1_t=sens_n1_t, valid=valid)
# compare pi saved
coeff_pi=np.load('flow_coeffs.npz')
for name in ['base_norm_l','sens_norm_l','base_norm_t','sens_norm_t']:
    diff=np.max(np.abs(coeff_pi[name]-locals()[name]))
    print(name, 'max diff', diff)
print('saved flow_coeffs_t.npz')