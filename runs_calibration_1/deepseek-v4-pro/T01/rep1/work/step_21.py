import pandapower as pp
import pandas as pd
import numpy as np

net0=pp.from_json('network.json'); Pbg=net0.load.p_mw.sum()
gen_df=pd.read_csv('generators.csv')
limits=pd.read_csv('limits.csv')
# Exclude ext_grid from denominator but still use ext_grid slack? Let's test scenario x flows with gen+sgen only shares of Ptotal_noext.
Ptotal_noext = gen_df[~gen_df.gen_id.str.startswith('ext_grid_')]['p_max_mw'].sum()
print('Ptotal_noext', Ptotal_noext)
def type_of(gid):
    if gid.startswith('gen_'): return 'gen'
    if gid.startswith('sgen_'): return 'sgen'
    if gid.startswith('ext_grid_'): return 'ext_grid'
gen_df['type']=gen_df.gen_id.apply(type_of)
gen_df['idx']=gen_df.gen_id.str.split('_').str[-1].astype(int)
def flows(x):
    netx=pp.from_json('network.json')
    factor=(netx.load.p_mw.sum()+x)/Ptotal_noext
    for _,row in gen_df.iterrows():
        if row.type=='ext_grid': continue
        if row.type=='gen': netx.gen.at[row.idx,'p_mw']=row.p_max_mw*factor
        elif row.type=='sgen': netx.sgen.at[row.idx,'p_mw']=row.p_max_mw*factor
    pp.create_load(netx,bus=8,p_mw=x,q_mvar=0.0)
    pp.rundcpp(netx,check_connectivity=False)
    return np.concatenate([netx.res_line.p_from_mw.values.astype(float), netx.res_trafo.p_hv_mw.values.astype(float)]), netx.res_ext_grid.p_mw.values
f0,_=flows(0); f1,_=flows(1); s=f1-f0
lims=limits.normal_mw.values.astype(float)
xmax=np.inf; bind=None
for i,(b,sl,L) in enumerate(zip(f0,s,lims)):
    if abs(sl)<1e-14: continue
    up=(L-b)/sl if sl>0 else (-L-b)/sl
    if up<xmax: xmax=up; bind=limits.branch_id[i]
print('xmax flow', xmax, bind, 'gen upper', Ptotal_noext-Pbg)
print('flows line9', f0[9], s[9])
