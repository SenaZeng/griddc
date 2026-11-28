import json, pandapower as pp, pandas as pd, numpy as np

ans = json.load(open('answer.json'))
value = ans['value']
dispatch = ans['dispatch']
gens = pd.read_csv('generators.csv')
limits = pd.read_csv('limits.csv')
net = pp.from_json('network.json')

# Validate dispatch keys and bounds
for i,row in gens.iterrows():
    gid=row.gen_id; v=dispatch[gid]
    assert 0 <= v <= row.p_max_mw + 1e-7, (gid,v,row.p_max_mw)
# sum generation
sum_gen = sum(dispatch[row.gen_id] for _,row in gens.iterrows())
background_load = net.load.p_mw.sum()
print('value', value, 'sum_gen', sum_gen, 'load', background_load, 'balance diff', sum_gen - background_load - value)

# Build net and run default DC
net = pp.from_json('network.json')
# add data center load
pp.create_load(net, bus=8, p_mw=value, q_mvar=0.0, name='datacenter')
for i,row in gens.iterrows():
    gid=row.gen_id; val=dispatch[gid]
    if gid.startswith('gen_'):
        net.gen.at[int(gid.split('_')[1]),'p_mw']=val
    elif gid.startswith('sgen_'):
        net.sgen.at[int(gid.split('_')[1]),'p_mw']=val
    # ext_grid not set
pp.rundcpp(net)
flows = np.concatenate([net.res_line.p_from_mw.values, net.res_trafo.p_hv_mw.values])
normal = limits.normal_mw.values
print('max violation', np.max(np.abs(flows)-normal))
print('violation count', np.sum(np.abs(flows) > normal + 1e-6))
print('ext_grid p', net.res_ext_grid.p_mw.values, 'dispatch ext', dispatch['ext_grid_0'])
# power balance from net
actual_total_gen = net.gen.p_mw.sum() + net.sgen.p_mw.sum() + net.res_ext_grid.p_mw.sum()
actual_total_load = net.load.p_mw.sum()
print('actual diff', actual_total_gen - actual_total_load)
print('binding branches:', [(limits.branch_id[k], flows[k], normal[k]) for k in range(len(normal)) if abs(abs(flows[k])-normal[k])<1e-5])
