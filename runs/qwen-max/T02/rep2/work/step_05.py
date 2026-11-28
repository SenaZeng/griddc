import pandapower as pp, pandas as pd, numpy as np, json
net = pp.from_json('network.json')
gens = pd.read_csv('generators.csv'); limits = pd.read_csv('limits.csv')
ans = json.load(open('answer_draft.json'))
Pdc = ans['value']; disp = ans['dispatch']
h = 1.0
net.load['p_mw'] = net.load['p_mw']*h
pp.create_load(net, bus=8, p_mw=Pdc)
for _,r in gens.iterrows():
    gid = r.gen_id; kind, idx = gid.split('_'); idx=int(idx)
    if kind=='gen': net.gen.at[idx,'p_mw'] = disp[gid]
    elif kind=='sgen': net.sgen.at[idx,'p_mw'] = disp[gid]
    # ext_grid: slack, determined by balance
pp.rundcpp(net)
print('ext_grid result p_mw:', net.res_ext_grid.p_mw.values, ' dispatch:', disp['ext_grid_0'])
ok=True
for _,r in limits.iterrows():
    kind, idx = r.branch_id.split('_'); idx=int(idx)
    f = net.res_line.at[idx,'p_from_mw'] if kind=='line' else net.res_trafo.at[idx,'p_hv_mw']
    if abs(f) > r.normal_mw + 1e-6:
        ok=False; print('VIOLATION', r.branch_id, f, r.normal_mw)
    if abs(abs(f)-r.normal_mw) < 1e-3:
        print('binding:', r.branch_id, round(f,4), r.normal_mw)
print('all limits ok:', ok)
print('balance: gen sum', sum(disp.values()), 'load+dc', net.load.p_mw.sum())
print('gen bounds ok:', all(-1e-9<=disp[r.gen_id]<=r.p_max_mw+1e-9 for _,r in gens.iterrows()))
# round tiny negatives
ans['dispatch'] = {k: float(max(0.0, round(v,6))) for k,v in disp.items()}
ans['value'] = float(round(Pdc,6))
json.dump(ans, open('answer.json','w'), indent=1)
print('Pdc =', ans['value'])