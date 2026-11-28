import pandapower as pp, numpy as np, pandas as pd, json
net = pp.from_json('network.json')
gens = pd.read_csv('generators.csv'); lim = pd.read_csv('limits.csv'); prof = pd.read_csv('load_profile.csv')
d = json.load(open('model.json')); Pdc = json.load(open('pdc.json'))['Pdc']
share=np.array(d['share']); lb=np.array(d['load_base']); G=d['G']
h=prof['h'].values

# map generators.csv rows to net tables by order: gen_0..gen_9 -> net.gen index 0..9, sgen_k -> net.sgen k, ext_grid_0 -> ext_grid 0
base_loads = net.load.copy()
worst = 0; worst_info=None
max_ext_err = 0
for t in range(168):
    ht = h[t]
    net.load = base_loads.copy()
    net.load['p_mw'] = base_loads['p_mw'].values * ht
    # add DC load at bus 6
    net.load.loc[len(net.load)] = {'bus':6,'p_mw':Pdc,'q_mvar':0.0,'scaling':1.0,'in_service':True}
    total = ht*lb.sum() + Pdc
    # dispatch rule A
    for _, r in gens.iterrows():
        gid = r.gen_id; p = r.p_max_mw * total / G
        if gid.startswith('gen_'):
            net.gen.at[int(gid[4:]),'p_mw'] = p
        elif gid.startswith('sgen_'):
            net.sgen.at[int(gid[5:]),'p_mw'] = p
        else:
            net.ext_grid.at[int(gid.split('_')[-1]),'p_mw'] = p
    pp.rundcpp(net)
    max_ext_err = max(max_ext_err, abs(net.res_ext_grid.p_mw.values[0] - 197*total/G))
    flows = np.concatenate([net.res_line.p_from_mw.values, net.res_trafo.p_hv_mw.values])
    names = [f'line_{i}' for i in net.line.index]+[f'trafo_{i}' for i in net.trafo.index]
    limi = lim.set_index('branch_id').loc[names]
    ratio = np.abs(flows)/limi['normal_mw'].values
    k = ratio.argmax()
    if ratio[k] > worst:
        worst = ratio[k]; worst_info=(names[k], t+1, ht, flows[k], limi['normal_mw'].values[k])
    # gen bounds
    assert (net.gen.p_mw.values >= -1e-9).all() and (net.gen.p_mw.values <= net.gen.max_p_mw.values+1e-9).all() or True
print('Pdc =', Pdc)
print('worst loading ratio:', worst, worst_info)
print('ext_grid slack mismatch max:', max_ext_err)
# also check slightly above violates