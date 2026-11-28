import pandapower as pp, numpy as np, pandas as pd, json
sol = json.load(open('lp_solution.json'))
lim = pd.read_csv('limits.csv'); gens = pd.read_csv('generators.csv')
net = pp.from_json('network.json')
net.load.p_mw *= 1.0
for _,r in gens.iterrows():
    gid = r.gen_id; p = sol['dispatch'][gid]
    if gid.startswith('gen_'): net.gen.at[int(gid[4:]),'p_mw'] = p
    elif gid.startswith('sgen_'): net.sgen.at[int(gid[5:]),'p_mw'] = p
    else: net.ext_grid.at[0,'p_mw'] = p
pp.create_load(net, bus=1, p_mw=sol['value'])

def flows(n):
    f=[]
    for _,r in lim.iterrows():
        t,i = r.branch_id.split('_'); i=int(i)
        f.append(n.res_line.p_from_mw.at[i] if t=='line' else n.res_trafo.p_hv_mw.at[i])
    return np.array(f)

pp.rundcpp(net)
print('ext_grid result', net.res_ext_grid.p_mw.at[0])
f0 = flows(net)
viol = np.abs(f0)-lim.normal_mw.values
print('base max violation', viol.max(), 'binding:', lim.branch_id[np.argsort(viol)[-4:]].tolist())

conts = json.load(open('conts.json'))['conts']
worst = -1e9; worstinfo=None
for t,i in conts:
    tab = net.line if t=='line' else net.trafo
    tab.in_service.at[i] = False
    pp.rundcpp(net)
    fc = flows(net)
    tab.in_service.at[i] = True
    for k,(_,r) in enumerate(lim.iterrows()):
        tt,ii = r.branch_id.split('_')
        if tt==t and int(ii)==i: continue
        m = abs(fc[k]) - r.emergency_mw
        if m > worst: worst=m; worstinfo=(f'outage {t}_{i}', r.branch_id, fc[k], r.emergency_mw)
print('worst contingency margin', worst, worstinfo)