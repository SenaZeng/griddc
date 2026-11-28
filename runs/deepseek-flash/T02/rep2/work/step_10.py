import pandapower as pp, numpy as np, pandas as pd, copy, json
net=pp.from_json('network.json'); gens=pd.read_csv('generators.csv')
ans=json.loads('''{}''')
disp={'gen_0': 20.0, 'gen_1': 20.0, 'gen_2': 83.7185000000001, 'gen_3': 0.0, 'gen_4': 12.0, 'gen_5': 155.0, 'gen_6': 400.0, 'gen_7': 400.0, 'gen_8': 50.0, 'gen_9': 155.0, 'sgen_0': 20.0, 'sgen_1': 76.0, 'sgen_2': 76.0, 'sgen_3': 20.0, 'sgen_4': 76.0, 'sgen_5': 76.0, 'sgen_6': 100.0, 'sgen_7': 100.0, 'sgen_8': 197.0, 'sgen_9': 197.0, 'sgen_10': 12.0, 'sgen_11': 12.0, 'sgen_12': 12.0, 'sgen_13': 12.0, 'sgen_14': 155.0, 'sgen_15': 50.0, 'sgen_16': 50.0, 'sgen_17': 50.0, 'sgen_18': 50.0, 'sgen_19': 50.0, 'sgen_20': 155.0, 'sgen_21': 350.0, 'ext_grid_0': 197.0}
dc=414.7435
n=copy.deepcopy(net)
n.load['p_mw']=n.load['p_mw']*1.0
pp.create_load(n,bus=8,p_mw=dc,name='datacenter')
# set gen p
gi=0; si=0
for _,r in gens.iterrows():
    gid=r.gen_id
    if gid.startswith('gen_'):
        n.gen.loc[int(gid.split('_')[1]),'p_mw']=disp[gid]
    elif gid.startswith('sgen_'):
        n.sgen.loc[int(gid.split('_')[1]),'p_mw']=disp[gid]
    # ext_grid slack
pp.rundcpp(n)
print('ext grid p', n.res_ext_grid.p_mw.values, 'sum gen', sum(disp.values()), 'load+dc', n.load.p_mw.sum())
fl=np.r_[n.res_line.p_from_mw.values, n.res_trafo.p_hv_mw.values]
branch_ids=[f'line_{i}' for i in range(33)]+[f'trafo_{i}' for i in range(5)]
lims=pd.read_csv('limits.csv').set_index('branch_id').loc[branch_ids].normal_mw.values
print('max viol',np.max(np.abs(fl)-lims))
for b,f,l in zip(branch_ids,fl,lims):
    print(f'{b:9s} {f:10.4f} {l:9.3f} slack {l-abs(f):9.4f}')
