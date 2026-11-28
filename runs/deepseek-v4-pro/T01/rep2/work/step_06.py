import pandapower as pp
import pandas as pd
import numpy as np
import json

net_template = pp.from_json('network.json')
gen_csv = pd.read_csv('generators.csv')
limits = pd.read_csv('limits.csv')
profile = pd.read_csv('load_profile.csv')
h = float(profile.loc[0,'h'])
Pmax_sum = gen_csv['p_max_mw'].sum()
print('Pmax_sum', Pmax_sum)
bg_load_total = float(net_template.load['p_mw'].sum())
print('bg_load_total', bg_load_total)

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
        gid = row['gen_id']; bus = int(row['bus']); pmax = float(row['p_max_mw'])
        p = pmax * total_load / Pmax_sum
        if gid.startswith('gen_'):
            j = int(gid.split('_')[1])
            net.gen.at[j, 'p_mw'] = p
        elif gid.startswith('sgen_'):
            j = int(gid.split('_')[1])
            net.sgen.at[j, 'p_mw'] = p
        elif gid.startswith('ext_grid_'):
            # ext_grid is slack; leave as slack, output will balance to rule A
            pass
        else:
            raise ValueError(gid)
    return net

def run(Pdc):
    net = build_net(Pdc)
    pp.rundcpp(net, trafo_model='pi', calculate_voltage_angles=True)
    return net

netA = run(0.0)
print('Pdc0 ext_grid p', netA.res_ext_grid[['p_mw']].to_string())
print('Pdc0 total gen', netA.res_gen['p_mw'].sum() + netA.res_sgen['p_mw'].sum() + netA.res_ext_grid['p_mw'].sum())
print('Pdc0 total load', netA.load['p_mw'].sum())
print('Pdc0 fixed gen sum', netA.res_gen['p_mw'].sum()+netA.res_sgen['p_mw'].sum())
print('Pdc0 expected ext output', 197.0 * netA.load['p_mw'].sum()/Pmax_sum)
print(netA.res_line[['p_from_mw','p_to_mw']].head(10))
print(netA.res_trafo[['p_from_mw','p_to_mw']].head())

netB = run(1.0)
print('Pdc1 ext_grid p', netB.res_ext_grid[['p_mw']].to_string())
print('Pdc1 total load', netB.load['p_mw'].sum())
print('Pdc1 total gen', netB.res_gen['p_mw'].sum()+netB.res_sgen['p_mw'].sum()+netB.res_ext_grid['p_mw'].sum())
for Pdc in [10, 100]:
    net = run(Pdc)
    f0 = netA.res_line['p_from_mw'].values
    f1 = netB.res_line['p_from_mw'].values
    f = net.res_line['p_from_mw'].values
    print('Pdc',Pdc,'max line diff from linear',np.max(np.abs(f - (f0 + (f1-f0)*Pdc))))
    t0 = netA.res_trafo['p_from_mw'].values; t1=netB.res_trafo['p_from_mw'].values; t=net.res_trafo['p_from_mw'].values
    print('trafo max diff', np.max(np.abs(t - (t0 + (t1-t0)*Pdc))))

f0 = netA.res_line['p_from_mw'].values
f1 = netB.res_line['p_from_mw'].values
t0 = netA.res_trafo['p_from_mw'].values
t1 = netB.res_trafo['p_from_mw'].values

rows=[]
for idx in range(len(limits)):
    bid = limits.loc[idx,'branch_id']; lim = limits.loc[idx,'normal_mw']
    if bid.startswith('line_'):
        j = int(bid.split('_')[1])
        a=f0[j]; b=f1[j]
    else:
        j = int(bid.split('_')[1])
        a=t0[j]; b=t1[j]
    sens = b-a
    lo=-np.inf; hi=np.inf
    if abs(sens)>1e-12:
        cand1=(-lim-a)/sens; cand2=(lim-a)/sens
        lo=max(lo, min(cand1,cand2))
        hi=min(hi, max(cand1,cand2))
    else:
        if abs(a)>lim+1e-9:
            lo=np.inf; hi=-np.inf
    rows.append((bid,a,b,sens,lim,lo,hi))
df=pd.DataFrame(rows, columns=['bid','flow0','flow1','sens','limit','lo','hi'])
pd.set_option('display.max_rows',100)
print(df.to_string())
lower=max(0.0, df['lo'].max())
upper=df['hi'].min()
print('lower', lower, 'upper', upper)
if upper>=lower:
    print('Answer candidate', upper)
else:
    print('infeasible')
