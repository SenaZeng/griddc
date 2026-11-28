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
lims=limits['normal_mw'].values.astype(float)
x_gen = Pmax_total - Pbg
x_flow = np.inf
bind=None
for i,(b,sl,L) in enumerate(zip(f0,s,lims)):
    if abs(sl)<1e-14:
        if abs(b)>L+1e-9:
            print('base violation', limits.branch_id[i], b, L)
        continue
    if sl>0:
        up=(L-b)/sl
    else:
        up=(-L-b)/sl
    if up < x_flow:
        x_flow=up; bind=limits.branch_id[i]
x_max = min(x_gen, x_flow)
print('Pbg', Pbg)
print('Pmax_total', Pmax_total)
print('x_gen_upper', x_gen)
print('x_flow', x_flow, 'binding', bind)
print('x_max', x_max)
# Verify
fmax=flows(x_max)
print('flows at xmax:')
for i,(bid,b,L) in enumerate(zip(limits.branch_id, fmax, lims)):
    flag=''
    if abs(b)>L+1e-7:
        flag=' VIOLATION'
    elif abs(abs(b)-L)<1e-7:
        flag=' BINDING'
    print(f'{bid:10s} {b: .10f} limit {L} {flag}')
print('max abs violations', np.max(np.abs(fmax)-lims))
print('line_9 should', fmax[9], lims[9])
# verify generator outputs bounds
x=x_max
factor=(Pbg+x)/Pmax_total
print('factor', factor)
print(gen_df.groupby('type')['p_max_mw'].sum())
print('expected gen by type', factor*gen_df.groupby('type')['p_max_mw'].sum())
