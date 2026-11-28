import pandapower as pp
import pandas as pd
import numpy as np

net_template = pp.from_json('network.json')
gen_csv = pd.read_csv('generators.csv')
limits = pd.read_csv('limits.csv')
profile = pd.read_csv('load_profile.csv')
h = float(profile.loc[0,'h'])
Pmax_sum = gen_csv['p_max_mw'].sum()
print('Pmax_sum', Pmax_sum)

def build_net(Pdc):
    net = pp.from_json('network.json')
    net.load['p_mw'] = net.load['p_mw'] * h
    mask = net.load['bus'] == 8
    if mask.any():
        net.load.loc[mask, 'p_mw'] += Pdc
    else:
        pp.create_load(net, 8, p_mw=Pdc, q_mvar=0)
    total_load = net.load['p_mw'].sum()
    for idx, row in gen_csv.iterrows():
        gid = row['gen_id']; pmax = float(row['p_max_mw'])
        p = pmax * total_load / Pmax_sum
        if gid.startswith('gen_'):
            j = int(gid.split('_')[1])
            net.gen.at[j, 'p_mw'] = p
        elif gid.startswith('sgen_'):
            j = int(gid.split('_')[1])
            net.sgen.at[j, 'p_mw'] = p
        elif gid.startswith('ext_grid_'):
            pass
    return net

def run(Pdc):
    net = build_net(Pdc)
    pp.rundcpp(net)  # default
    return net

netA = run(0.0)
netB = run(1.0)
print('ext p0', netA.res_ext_grid['p_mw'].values)
print('trafo columns ok')
print(netA.res_trafo[['p_hv_mw','p_lv_mw']].head())
# check linearity
for Pdc in [10,100,246.23]:
    net = run(Pdc)
    f0=netA.res_line['p_from_mw'].values; f1=netB.res_line['p_from_mw'].values; f=net.res_line['p_from_mw'].values
    t0=netA.res_trafo['p_hv_mw'].values; t1=netB.res_trafo['p_hv_mw'].values; t=net.res_trafo['p_hv_mw'].values
    print(Pdc, np.max(np.abs(f-(f0+(f1-f0)*Pdc))), np.max(np.abs(t-(t0+(t1-t0)*Pdc))))
    print('line_9 flow', f[9], 'limit', limits[limits.branch_id=='line_9']['normal_mw'].values)

f0=netA.res_line['p_from_mw'].values; f1=netB.res_line['p_from_mw'].values
t0=netA.res_trafo['p_hv_mw'].values; t1=netB.res_trafo['p_hv_mw'].values
rows=[]
for idx in range(len(limits)):
    bid = limits.loc[idx,'branch_id']; lim=float(limits.loc[idx,'normal_mw'])
    if bid.startswith('line_'):
        j=int(bid.split('_')[1]); a=f0[j]; b=f1[j]
    else:
        j=int(bid.split('_')[1]); a=t0[j]; b=t1[j]
    sens=b-a
    lo=-np.inf; hi=np.inf
    if abs(sens)>1e-12:
        c1=(-lim-a)/sens; c2=(lim-a)/sens
        lo=max(lo,min(c1,c2)); hi=min(hi,max(c1,c2))
    else:
        if abs(a)>lim+1e-9: lo=np.inf; hi=-np.inf
    rows.append((bid,a,b,sens,lim,lo,hi))
df=pd.DataFrame(rows,columns=['bid','flow0','flow1','sens','limit','lo','hi'])
pd.set_option('display.max_rows',100)
print(df.to_string())
lower=max(0.0, df['lo'].max()); upper=df['hi'].min()
print('lower', lower, 'upper', upper)
print('answer candidate', upper)
