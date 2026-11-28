import json, copy, numpy as np, pandas as pd, pandapower as pp
ans=json.load(open('answer.json')); gens=pd.read_csv('generators.csv'); limits=pd.read_csv('limits.csv')
net=pp.from_json('network.json')
load_bus=net.load.groupby('bus').p_mw.sum()
n=copy.deepcopy(net)
n.gen['p_mw']=0.0; n.sgen['p_mw']=0.0; n.sgen['q_mvar']=0.0
for i,(_,r) in enumerate(n.gen.iterrows()): n.gen.loc[i,'p_mw']=ans['dispatch'][f'gen_{i}']
for i,(_,r) in enumerate(n.sgen.iterrows()): n.sgen.loc[i,'p_mw']=ans['dispatch'][f'sgen_{i}']
n.ext_grid.loc[0,'p_mw']=ans['dispatch']['ext_grid_0']
n.load.loc[len(n.load)]=dict(name=None,bus=8,p_mw=ans['value'],q_mvar=0.0,const_z_percent=0,const_i_percent=0,scaling=1.0,in_service=True,type=None,controllable=False)
pp.rundcpp(n)
f=np.concatenate([n.res_line.p_from_mw.values,n.res_trafo.p_hv_mw.values])
lim=limits.normal_mw.values
print('max overflow', (np.abs(f)-lim).max())
print('balance: sum gen+ext', sum(ans['dispatch'].values()), 'load+dc', load_bus.sum()+ans['value'])
print('ext_grid slack', n.res_ext_grid.p_mw.values)
print('gen count', len(ans['dispatch']), 'gens', len(gens))
