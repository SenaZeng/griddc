import pandapower as pp
import pandas as pd
import numpy as np

net0 = pp.from_json('network.json')
Pbg = net0.load.p_mw.sum()
gen_df = pd.read_csv('generators.csv')
Pmax_total = gen_df['p_max_mw'].sum()
def type_of(gid):
    if gid.startswith('gen_'): return 'gen'
    if gid.startswith('sgen_'): return 'sgen'
    if gid.startswith('ext_grid_'): return 'ext_grid'
gen_df['type'] = gen_df['gen_id'].apply(type_of)
gen_df['idx'] = gen_df['gen_id'].str.split('_').str[-1].astype(int)

def flows(x):
    netx = pp.from_json('network.json')
    factor=(netx.load.p_mw.sum()+x)/Pmax_total
    for _,row in gen_df.iterrows():
        if row['type']=='ext_grid': continue
        pmax=row['p_max_mw']
        if row['type']=='gen': netx.gen.at[row['idx'],'p_mw']=pmax*factor
        elif row['type']=='sgen': netx.sgen.at[row['idx'],'p_mw']=pmax*factor
    pp.create_load(netx,bus=8,p_mw=x,q_mvar=0.0)
    pp.rundcpp(netx,check_connectivity=False)
    return netx.res_line['p_from_mw'].values.astype(float), netx.res_trafo[['p_hv_mw','p_lv_mw']].values.astype(float)
l,t=flows(246.22997500016953)
print(t)
print('sum hv+lv', t.sum(axis=1))
