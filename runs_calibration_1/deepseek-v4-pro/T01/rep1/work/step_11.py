import pandapower as pp
import pandas as pd
import numpy as np

net = pp.from_json('network.json')
gen_df = pd.read_csv('generators.csv')
limits = pd.read_csv('limits.csv')
Pmax_total = gen_df['p_max_mw'].sum()
print('Pmax_total', Pmax_total)
print(gen_df.groupby('gen_id').head())
# parse types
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
print(gen_df.groupby('type').agg(n=('p_max_mw','size'), pmax=('p_max_mw','sum')))
print('background total', net.load.p_mw.sum())

def run_scenario(x, verbose=False):
    netx = pp.from_json('network.json')
    total_load = netx.load.p_mw.sum() + x
    factor = total_load / Pmax_total
    for _, row in gen_df.iterrows():
        t = row['type']
        idx = row['idx']
        pmax = row['p_max_mw']
        if t == 'ext_grid':
            # no p_mw column
            continue
        if t == 'gen':
            netx.gen.at[idx,'p_mw'] = pmax*factor
        elif t == 'sgen':
            netx.sgen.at[idx,'p_mw'] = pmax*factor
    # add data center load at bus8
    pp.create_load(netx, bus=8, p_mw=x, q_mvar=0.0, name='dc')
    pp.rundcpp(netx, check_connectivity=False)
    line_flows = netx.res_line['p_from_mw'].values.copy()
    trafo_flows = netx.res_trafo['p_hv_mw'].values.copy()
    if verbose:
        print('x', x)
        print('ext_grid p', netx.res_ext_grid[['p_mw']])
        print('total gen+sgen', netx.res_gen.p_mw.sum() + netx.res_sgen.p_mw.sum(), 'total load', netx.load.p_mw.sum())
        print('line_flows', line_flows)
        print('trafo_flows', trafo_flows)
    return line_flows, trafo_flows

for x in [0, 1, 10]:
    l,t = run_scenario(x, verbose=True)
    print('flows x=',x, 'l', l, 't', t)
