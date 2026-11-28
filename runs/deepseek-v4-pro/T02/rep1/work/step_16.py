import json, pandas as pd, numpy as np, pandapower as pp
from pathlib import Path
ans=json.loads(Path('answer.json').read_text())
gens=pd.read_csv('generators.csv')
limits=pd.read_csv('limits.csv')
net=pp.from_json('network.json')
# set
for gid,p in ans['dispatch'].items():
    if gid.startswith('gen_'):
        net.gen.at[int(gid.split('_')[1]),'p_mw']=p
    elif gid.startswith('sgen_'):
        net.sgen.at[int(gid.split('_')[1]),'p_mw']=p
    elif gid=='ext_grid_0':
        pass
pp.create_load(net, bus=8, p_mw=ans['value'], q_mvar=0.0, name='dc')
pp.rundcpp(net, init='flat')
f=np.r_[net.res_line['p_from_mw'].values, net.res_trafo['p_hv_mw'].values]
lim=limits['normal_mw'].values
print('converged', net.converged)
print('min margin', (lim-np.abs(f)).min())
print('max abs flow', np.abs(f).max())
print('ext_grid p', net.res_ext_grid.p_mw.iloc[0])
print('dispatch sum', sum(ans['dispatch'].values()))
print('total load', net.load.p_mw.sum())
print('balance diff', sum(ans['dispatch'].values()) - net.load.p_mw.sum())
print('violations', np.where(np.abs(f)>lim+1e-7)[0])
# unit ranges
for gid,p in ans['dispatch'].items():
    pmax=gens.loc[gens.gen_id==gid,'p_max_mw'].iloc[0]
    if p < -1e-9 or p > pmax+1e-9:
        print('range viol', gid,p,pmax)
print('done')
