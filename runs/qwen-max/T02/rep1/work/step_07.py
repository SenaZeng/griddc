import pandapower as pp, numpy as np, pandas as pd, json
net = pp.from_json('network.json')
gens = pd.read_csv('generators.csv')
limits = pd.read_csv('limits.csv')
x = np.load('sol.npy'); ng = len(gens); g = x[:ng]; Pdc = float(x[-1])

for col in ['gen','sgen']:
    net[col].p_mw = 0.0
net.ext_grid.p_mw = 0.0
for gid, val in zip(gens.gen_id, g):
    typ, idx = gid.rsplit('_',1); idx=int(idx)
    net[typ].at[idx,'p_mw'] = val
pp.create_load(net, bus=8, p_mw=Pdc)
pp.rundcpp(net)
order = [f'line_{i}' for i in net.line.index] + [f'trafo_{i}' for i in net.trafo.index]
fl = np.concatenate([net.res_line.p_from_mw.values, net.res_trafo.p_hv_mw.values])
ft = np.concatenate([net.res_line.p_to_mw.values, net.res_trafo.p_lv_mw.values])
lim = limits.set_index('branch_id').loc[order].normal_mw.values
viol = np.maximum(np.abs(fl), np.abs(ft)) - lim
print('Pdc', Pdc)
print('max violation', viol.max())
print('ext_grid result p', net.res_ext_grid.p_mw.values)
print('sum gen', g.sum(), 'total load incl dc', net.load.p_mw.sum())
for i in np.argsort(-viol)[:6]:
    print(order[i], round(fl[i],4), lim[i])
dispatch = {gid: float(max(0.0, val)) for gid,val in zip(gens.gen_id, g)}
ans = {"value": Pdc, "dispatch": dispatch}
json.dump(ans, open('answer.json','w'), indent=1)
print('answer written; n dispatch =', len(dispatch))