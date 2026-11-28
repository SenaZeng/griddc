import pandapower as pp, pandas as pd, numpy as np, json
net = pp.from_json('network.json')
gens = pd.read_csv('generators.csv'); limits = pd.read_csv('limits.csv')
prof = pd.read_csv('load_profile.csv').sort_values('hour'); h = prof.h.values
sol = np.load('sol.npz'); P=sol['P']; x=sol['x']
load0 = np.zeros(len(net.bus))
for _, r in net.load.iterrows(): load0[int(r.bus)] += r.p_mw
Ptot = gens.p_max_mw.sum()
lim_map = limits.set_index('branch_id')
lim = np.array([lim_map.at[f'line_{i}','normal_mw'] for i in net.line.index] +
               [lim_map.at[f'trafo_{i}','normal_mw'] for i in net.trafo.index])
base_load = net.load.p_mw.copy()
pp.create_load(net, bus=0, p_mw=0.0)
dc_idx = len(net.load)-1
worst = -1e9; worst_rigid = -1e9
Pr = json.load(open('answer.json'))['rigid_value']
for t in range(len(h)):
    total = h[t]*load0.sum() + x[t]
    net.load.p_mw = base_load*h[t]
    net.load.at[dc_idx,'p_mw'] = x[t]
    for _, r in gens.iterrows():
        gid=r.gen_id; p=r.p_max_mw*total/Ptot
        if gid.startswith('gen_'): net.gen.at[int(gid[4:]),'p_mw']=p
        elif gid.startswith('sgen_'): net.sgen.at[int(gid[5:]),'p_mw']=p
    pp.rundcpp(net)
    f = np.concatenate([net.res_line.p_from_mw.values, net.res_trafo.p_hv_mw.values])
    worst = max(worst, np.max(np.abs(f)-lim))
    # rigid check at Pr
    total = h[t]*load0.sum() + Pr
    net.load.at[dc_idx,'p_mw'] = Pr
    for _, r in gens.iterrows():
        gid=r.gen_id; p=r.p_max_mw*total/Ptot
        if gid.startswith('gen_'): net.gen.at[int(gid[4:]),'p_mw']=p
        elif gid.startswith('sgen_'): net.sgen.at[int(gid[5:]),'p_mw']=p
    pp.rundcpp(net)
    f = np.concatenate([net.res_line.p_from_mw.values, net.res_trafo.p_hv_mw.values])
    worst_rigid = max(worst_rigid, np.max(np.abs(f)-lim))
print('flex worst violation (MW):', worst)
print('rigid worst violation (MW):', worst_rigid)
print('answer:', open('answer.json').read())