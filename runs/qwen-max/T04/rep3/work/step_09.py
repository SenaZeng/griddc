import pandapower as pp, numpy as np, pandas as pd, json, networkx as nx
ans = json.load(open('answer_draft.json'))
disp = ans['dispatch']; d = ans['value']
net = pp.from_json('network.json')
gens = pd.read_csv('generators.csv')
limits = pd.read_csv('limits.csv').set_index('branch_id')

# apply dispatch
for i,row in gens.iterrows():
    gid = row['gen_id']; p = disp[gid]
    if gid.startswith('gen_'):
        net.gen.at[int(gid.split('_')[1]), 'p_mw'] = p
    elif gid.startswith('sgen_'):
        net.sgen.at[int(gid.split('_')[1]), 'p_mw'] = p
    else:  # ext_grid_0 -> represent as sgen at its bus (slack balances ~0)
        pp.create_sgen(net, bus=int(row['bus']), p_mw=p)
# data center load at bus 1
pp.create_load(net, bus=1, p_mw=d)

branch_names = [f'line_{i}' for i in range(len(net.line))] + [f'trafo_{i}' for i in range(len(net.trafo))]
def flows(net):
    pp.rundcpp(net)
    f = np.concatenate([net.res_line['p_from_mw'].values, net.res_trafo['p_hv_mw'].values])
    return f

f0 = flows(net)
print('slack ext_grid p (should ~0):', net.res_ext_grid['p_mw'].values)
ok = True
for k,name in enumerate(branch_names):
    if abs(f0[k]) > limits.loc[name,'normal_mw'] + 1e-6:
        ok=False; print('NORMAL VIOLATION', name, f0[k])
print('normal ok:', ok, 'max ratio:', max(abs(f0[k])/limits.loc[n,'normal_mw'] for k,n in enumerate(branch_names)))

# contingencies
fb = list(net.line.from_bus)+list(net.trafo.hv_bus); tb=list(net.line.to_bus)+list(net.trafo.lv_bus)
worst = 0; worstname=None
for c,name in enumerate(branch_names):
    G = nx.Graph(); G.add_nodes_from(range(len(net.bus)))
    for k in range(len(branch_names)):
        if k!=c: G.add_edge(fb[k],tb[k])
    if not nx.is_connected(G): continue
    if c < len(net.line): net.line.at[c,'in_service']=False
    else: net.trafo.at[c-len(net.line),'in_service']=False
    fc = flows(net)
    for k,nm in enumerate(branch_names):
        if k==c: continue
        r = abs(fc[k])/limits.loc[nm,'emergency_mw']
        if r>worst: worst=r; worstname=(name,nm)
        if r > 1+1e-6: print('EMERG VIOLATION', name, nm, fc[k], limits.loc[nm,'emergency_mw'])
    if c < len(net.line): net.line.at[c,'in_service']=True
    else: net.trafo.at[c-len(net.line),'in_service']=True
print('worst emergency ratio:', worst, worstname)
print('balance check: sum gen =', sum(disp.values()), ' load+dc =', net.load.p_mw.sum())
print('gen bounds ok:', all(-1e-9<=disp[r.gen_id]<=r.p_max_mw+1e-9 for _,r in gens.iterrows()))