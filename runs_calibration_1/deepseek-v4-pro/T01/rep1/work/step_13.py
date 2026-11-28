import numpy as np, pandas as pd
# reuse numbers manually? Let's recompute quickly by importing previous? run all again with bound calc.
import pandapower as pp
import pandas as pd
import numpy as np

net0 = pp.from_json('network.json')
Pbg = net0.load.p_mw.sum()
gen_df = pd.read_csv('generators.csv')
limits = pd.read_csv('limits.csv')
Pmax_total = gen_df['p_max_mw'].sum()

def type_of(gid):
    if gid.startswith('gen_'): return 'gen'
    if gid.startswith('sgen_'): return 'sgen'
    if gid.startswith('ext_grid_'): return 'ext_grid'
    raise ValueError
gen_df['type'] = gen_df['gen_id'].apply(type_of)
gen_df['idx'] = gen_df['gen_id'].str.split('_').str[-1].astype(int)

def flows(x):
    netx = pp.from_json('network.json')
    factor = (netx.load.p_mw.sum() + x) / Pmax_total
    for _, row in gen_df.iterrows():
        if row['type'] == 'ext_grid': continue
        pmax = row['p_max_mw']
        if row['type'] == 'gen':
            netx.gen.at[row['idx'],'p_mw'] = pmax*factor
        elif row['type'] == 'sgen':
            netx.sgen.at[row['idx'],'p_mw'] = pmax*factor
    pp.create_load(netx, bus=8, p_mw=x, q_mvar=0.0, name='dc')
    pp.rundcpp(netx, check_connectivity=False)
    return np.concatenate([netx.res_line['p_from_mw'].values.astype(float), netx.res_trafo['p_hv_mw'].values.astype(float)])

f0=flows(0.0); f1=flows(1.0); s=f1-f0
lims = limits['normal_mw'].values.astype(float)
x_max = Pmax_total - Pbg
binding=None
for i,(b,sl,L) in enumerate(zip(f0,s,lims)):
    if abs(sl) < 1e-12:
        if abs(b) > L + 1e-9:
            print('infeasible base', i, b, L)
        continue
    if sl > 0:
        upper = (L - b)/sl
    else:
        upper = (-L - b)/sl
    print(f'{limits.branch_id[i]:10s} base={b:12.6f} limit={L:10.3f} slope={sl:12.8f} upper={upper:12.6f}')
    if upper < x_max:
        x_max = upper
        binding=limits.branch_id[i]
print('x_max from flows', x_max, 'binding', binding)
print('generation upper', Pmax_total - Pbg)
print('f0', f0)
