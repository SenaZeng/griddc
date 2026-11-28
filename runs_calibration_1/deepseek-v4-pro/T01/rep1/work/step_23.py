script = r'''import json
import pandapower as pp
import pandas as pd
import numpy as np

net0 = pp.from_json('network.json')
Pbg = net0.load.p_mw.sum()
gen_df = pd.read_csv('generators.csv')
limits = pd.read_csv('limits.csv')
Pmax_total = gen_df['p_max_mw'].sum()

def type_of(gid):
    if gid.startswith('gen_'):
        return 'gen'
    if gid.startswith('sgen_'):
        return 'sgen'
    if gid.startswith('ext_grid_'):
        return 'ext_grid'
    raise ValueError(gid)

gen_df['type'] = gen_df['gen_id'].apply(type_of)
gen_df['idx'] = gen_df['gen_id'].str.split('_').str[-1].astype(int)

def branch_flows(x):
    net = pp.from_json('network.json')
    factor = (net.load.p_mw.sum() + x) / Pmax_total
    for _, row in gen_df.iterrows():
        if row['type'] == 'ext_grid':
            continue
        pmax = row['p_max_mw']
        if row['type'] == 'gen':
            net.gen.at[row['idx'], 'p_mw'] = pmax * factor
        elif row['type'] == 'sgen':
            net.sgen.at[row['idx'], 'p_mw'] = pmax * factor
    pp.create_load(net, bus=8, p_mw=x, q_mvar=0.0, name='dc')
    pp.rundcpp(net, check_connectivity=False)
    return np.concatenate([net.res_line['p_from_mw'].values.astype(float),
                           net.res_trafo['p_hv_mw'].values.astype(float)])

f0 = branch_flows(0.0)
f1 = branch_flows(1.0)
slope = f1 - f0
normal_limits = limits['normal_mw'].values.astype(float)

x_max_flow = np.inf
binding = None
for i, (b, s, lim) in enumerate(zip(f0, slope, normal_limits)):
    if abs(s) < 1e-14:
        if abs(b) > lim + 1e-9:
            raise RuntimeError(f'{limits.branch_id[i]} base flow violation')
        continue
    upper = (lim - b) / s if s > 0 else (-lim - b) / s
    if upper < x_max_flow:
        x_max_flow = upper
        binding = limits.branch_id[i]

x_max = min(Pmax_total - Pbg, x_max_flow)
with open('answer.json', 'w', encoding='utf-8') as f:
    json.dump({'value': x_max}, f)
print(x_max, binding)
'''
with open('solve.py', 'w', encoding='utf-8') as f:
    f.write(script)
print('solve.py written')
