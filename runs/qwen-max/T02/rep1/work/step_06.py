import pandapower as pp, numpy as np, pandas as pd, json
net = pp.from_json('network.json')
gens = pd.read_csv('generators.csv')
limits = pd.read_csv('limits.csv')
x = np.load('sol.npy'); ng = len(gens); g = x[:ng]; Pdc = x[-1]

# apply dispatch
for col in ['gen','sgen']:
    net[col].p_mw = 0.0
net.ext_grid.p_mw = 0.0
for gid, val in zip(gens.gen_id, g):
    typ, idx = gid.rsplit('_',1); idx=int(idx)
    net[typ].at[idx,'p_mw'] = val
# data center load at bus 8
pp.create_load(net, bus=8, p_mw=Pdc)
pp.rundcpp(net)
order = [f'line_{i}' for i in net.line.index] + [f'trafo_{i}' for i in net.trafo.index]
fl = np.concatenate([net.res_line.p_from_mw.values, net.res_trafo.p_hv_mw.values])
ft = np.concatenate([net.res_line.p_to_mw.values, net.res_trafo.p_lv_mw.values])
lim = limits.set_index('branch_id').loc[order]
viol = np.maximum(np.abs(fl), np.abs(ft)) - lim.normal_mw.values
print('Pdc', Pdc)
print('max violation', viol.max())
print('ext_grid result p', net.res_ext_grid.p_mw.values, 'assigned', g[gens.gen_id=='ext_grid_0'].iloc[0])
print('balance check: sum gen', g.sum(), 'load+dc', net.load.p_mw.sum())
for i in np.argsort(-viol)[:6]:
    print(order[i], fl[i], lim.normal_mw.values[i])
# write answer
dispatch = {gid: float(max(0.0, val)) for gid,val in zip(gens.gen_id, g)}
ans = {"value": float(Pdc), "dispatch": dispatch}
json.dump(ans, open('answer.json','w'), indent=1)
print('written')