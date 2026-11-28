import pandapower as pp, pandas as pd, numpy as np
gen_csv=pd.read_csv('generators.csv'); limits=pd.read_csv('limits.csv')
# exclude ext_grid from Pmax and do not dispatch it (slack output ~0)
Pmax_sum_ex = gen_csv[~gen_csv['gen_id'].str.startswith('ext_grid')]['p_max_mw'].sum()
print('Pmax excl ext', Pmax_sum_ex)

def build(Pdc):
    net=pp.from_json('network.json')
    net.load.loc[net.load['bus']==8,'p_mw']+=Pdc
    total=net.load['p_mw'].sum()
    for _,row in gen_csv.iterrows():
        gid=row['gen_id']; pmax=float(row['p_max_mw']); p=pmax*total/Pmax_sum_ex
        if gid.startswith('gen_'):
            net.gen.at[int(gid.split('_')[1]),'p_mw']=p
        elif gid.startswith('sgen_'):
            net.sgen.at[int(gid.split('_')[1]),'p_mw']=p
    return net
def run(P):
    net=build(P); pp.rundcpp(net); return net
n0=run(0); n1=run(1)
f0=n0.res_line['p_from_mw'].values; f1=n1.res_line['p_from_mw'].values
t0=n0.res_trafo['p_hv_mw'].values; t1=n1.res_trafo['p_hv_mw'].values
hi=np.inf
for idx,row in limits.iterrows():
    bid=row['branch_id']; lim=float(row['normal_mw'])
    if bid.startswith('line_'):
        j=int(bid.split('_')[1]); a=f0[j]; b=f1[j]
    else:
        j=int(bid.split('_')[1]); a=t0[j]; b=t1[j]
    s=b-a
    if abs(s)>1e-12:
        c1=(-lim-a)/s; c2=(lim-a)/s; lo=min(c1,c2); h=max(c1,c2)
    else:
        lo=-np.inf; h=np.inf
    if h<hi:
        print('new min upper',bid,h,'lo',lo)
        hi=h
print('answer excl ext', hi, 'ext p0', n0.res_ext_grid['p_mw'].values, 'ext p1', n1.res_ext_grid['p_mw'].values)
