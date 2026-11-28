import pandapower as pp, pandas as pd, numpy as np, warnings
warnings.filterwarnings('ignore')
net = pp.from_json('network.json')
gens = pd.read_csv('generators.csv')
limits = pd.read_csv('limits.csv')
Pmax_total = gens['p_max_mw'].sum()
load_total = net.load.p_mw.sum()
pdc = 246.22997500016953
D = load_total + pdc
k = D / Pmax_total
pp.create_load(net, bus=8, p_mw=pdc, q_mvar=0, name='dc')
for _, row in gens.iterrows():
    gid=row['gen_id']; p=row['p_max_mw']*k
    if gid.startswith('gen_'):
        net.gen.at[int(gid.split('_')[1]), 'p_mw'] = p
    elif gid.startswith('sgen_'):
        net.sgen.at[int(gid.split('_')[1]), 'p_mw'] = p
pp.rundcpp(net, init='flat')
lim_map = limits.set_index('branch_id')['normal_mw'].to_dict()
rows=[]
for idx in net.line.index:
    f=net.res_line.at[idx,'p_from_mw']
    name=f'line_{idx}'
    rows.append((name, f, abs(f), lim_map[name], abs(f)/lim_map[name]))
for idx in net.trafo.index:
    f=net.res_trafo.at[idx,'p_hv_mw']
    name=f'trafo_{idx}'
    rows.append((name, f, abs(f), lim_map[name], abs(f)/lim_map[name]))
rows_sorted=sorted(rows, key=lambda x: -x[4])
for r in rows_sorted[:12]:
    print(r)
print('ext p', net.res_ext_grid.p_mw[0], 'expected', 197*k)
# Check generator limits
for typ in ['gen','sgen']:
    tab = net.gen if typ=='gen' else net.sgen
    res = net.res_gen if typ=='gen' else net.res_sgen
    for idx,row in tab.iterrows():
        gid=f'{typ}_{idx}'
        maxv = gens.loc[gens.gen_id==gid,'p_max_mw'].values[0]
        p = res.at[idx,'p_mw']
        if p < -1e-9 or p > maxv + 1e-9:
            print('gen limit violation', gid, p, maxv)
print('all gen p within limits check done')
