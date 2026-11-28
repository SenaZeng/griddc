import pandapower as pp
import pandas as pd
import numpy as np

net0 = pp.from_json('network.json')
Pbg = net0.load.p_mw.sum()
gen_df = pd.read_csv('generators.csv')
limits = pd.read_csv('limits.csv')
Pmax_total = gen_df['p_max_mw'].sum()

def type_of(gen_id):
    if gen_id.startswith('gen_'):
        return 'gen'
    elif gen_id.startswith('sgen_'):
        return 'sgen'
    elif gen_id.startswith('ext_grid_'):
        return 'ext_grid'
    else:
        raise ValueError(gen_id)
gen_df['type'] = gen_df['gen_id'].apply(type_of)
gen_df['idx'] = gen_df['gen_id'].str.split('_').str[-1].astype(int)

def run_flows(x):
    netx = pp.from_json('network.json')
    total_load = netx.load.p_mw.sum() + x
    factor = total_load / Pmax_total
    for _, row in gen_df.iterrows():
        t = row['type']; idx = row['idx']; pmax = row['p_max_mw']
        if t == 'ext_grid':
            continue
        if t == 'gen':
            netx.gen.at[idx,'p_mw'] = pmax*factor
        elif t == 'sgen':
            netx.sgen.at[idx,'p_mw'] = pmax*factor
    pp.create_load(netx, bus=8, p_mw=x, q_mvar=0.0, name='dc')
    pp.rundcpp(netx, check_connectivity=False)
    lf = netx.res_line['p_from_mw'].values.astype(float)
    tf = netx.res_trafo['p_hv_mw'].values.astype(float)
    return np.concatenate([lf, tf])

f0 = run_flows(0.0)
f1 = run_flows(1.0)
f100 = run_flows(100.0)
print('Pbg', Pbg, 'Pmax_total', Pmax_total, 'gen upper x', Pmax_total-Pbg)
print('slope (f1-f0)')
s = f1 - f0
print(s)
print('check f100 vs f0+100*s max diff', np.max(np.abs(f100 - (f0+100*s))))

# build branch list
branch_limits = []
for _, row in limits.iterrows():
    branch_limits.append(row['normal_mw'])
branch_limits = np.array(branch_limits)
print('base flows vs limits:')
for i in range(len(f0)):
    print(i, 'base', f0[i], 'limit', branch_limits[i], 'slope', s[i])
