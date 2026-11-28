import pandapower as pp
import pandas as pd
import numpy as np
import json, os

gen_csv = pd.read_csv('generators.csv')
limits = pd.read_csv('limits.csv')
profile = pd.read_csv('load_profile.csv')
h = float(profile.loc[0,'h'])
Pmax_sum = float(gen_csv['p_max_mw'].sum())
print('Pmax_sum', Pmax_sum)

def build_net(Pdc):
    net = pp.from_json('network.json')
    net.load['p_mw'] = net.load['p_mw'] * h
    mask = net.load['bus'] == 8
    if mask.any():
        net.load.loc[mask, 'p_mw'] += Pdc
    else:
        pp.create_load(net, 8, p_mw=Pdc, q_mvar=0)
    total_load = float(net.load['p_mw'].sum())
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
            # slack, output balances to rule A
            pass
        else:
            raise ValueError(gid)
    return net

def run(Pdc):
    net = build_net(Pdc)
    pp.rundcpp(net)  # default options as required
    return net

# base sensitivity using exact two points
n0 = run(0.0)
n1 = run(1.0)
f0 = n0.res_line['p_from_mw'].values.astype(float)
f1 = n1.res_line['p_from_mw'].values.astype(float)
t0 = n0.res_trafo['p_hv_mw'].values.astype(float)
t1 = n1.res_trafo['p_hv_mw'].values.astype(float)

bounds_low = []  # Pdc must be >= these
bounds_high = [] # Pdc must be <= these
for idx, row in limits.iterrows():
    bid = row['branch_id']; lim = float(row['normal_mw'])
    if bid.startswith('line_'):
        j = int(bid.split('_')[1]); a=f0[j]; b=f1[j]
    else:
        j = int(bid.split('_')[1]); a=t0[j]; b=t1[j]
    sens = b - a
    if abs(sens) > 1e-12:
        c1 = (-lim - a)/sens
        c2 = (lim - a)/sens
        lo = min(c1, c2)
        hi = max(c1, c2)
    else:
        if abs(a) > lim + 1e-9:
            lo, hi = np.inf, -np.inf
        else:
            lo, hi = -np.inf, np.inf
    bounds_low.append(lo)
    bounds_high.append(hi)
    if hi < 246.3:
        print('Binding-ish branch', bid, 'a',a,'sens',sens,'lim',lim,'lo',lo,'hi',hi)

lower = max(0.0, max(bounds_low))
upper = min(bounds_high)
print('Feasible Pdc interval: [', lower, ',', upper, ']')
Pdc_max = upper
print('Pdc_max high precision:', repr(Pdc_max))

# Verification at Pdc_max and Pdc_max + 0.001
for P in [0.0, Pdc_max, Pdc_max + 0.001]:
    net = run(P)
    line_flows = net.res_line['p_from_mw'].values.astype(float)
    trafo_flows = net.res_trafo['p_hv_mw'].values.astype(float)
    viol = []
    for idx, row in limits.iterrows():
        bid = row['branch_id']; lim = float(row['normal_mw'])
        if bid.startswith('line_'):
            j = int(bid.split('_')[1]); flow = line_flows[j]
        else:
            j = int(bid.split('_')[1]); flow = trafo_flows[j]
        if abs(flow) > lim + 1e-9:
            viol.append((bid, float(flow), lim, float(abs(flow)-lim)))
    total_load = float(net.load['p_mw'].sum())
    total_gen = float(net.res_gen['p_mw'].sum() + net.res_sgen['p_mw'].sum() + net.res_ext_grid['p_mw'].sum())
    ext_p = float(net.res_ext_grid['p_mw'].sum())
    print('Pdc',P,'total_load',total_load,'total_gen',total_gen,'ext_p',ext_p,'violations',viol[:5])

answer = {"value": float(Pdc_max)}
with open('answer.json', 'w') as f:
    json.dump(answer, f)
print('wrote answer.json', answer)
