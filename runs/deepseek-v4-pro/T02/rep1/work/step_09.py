import pandapower as pp
import pandas as pd
import numpy as np
import copy, json
from pathlib import Path
net=pp.from_json('network.json')
gens=pd.read_csv('generators.csv')
limits=pd.read_csv('limits.csv')
sol=json.load(open('lp_solution.json'))
L=sol['L']; dispatch=sol['dispatch']
# set gen/sgen p
for j,row in gens.iterrows():
    gid=row['gen_id']; bus=int(row['bus']); p=dispatch[gid]
    if gid.startswith('gen_'):
        idx=int(gid.split('_')[1])
        net.gen.at[idx,'p_mw']=p
    elif gid.startswith('sgen_'):
        idx=int(gid.split('_')[1])
        net.sgen.at[idx,'p_mw']=p
    elif gid=='ext_grid_0':
        # cannot set ext_grid p; do nothing
        pass
# add data center load at bus 8
pp.create_load(net, bus=8, p_mw=L, q_mvar=0.0, name='datacenter')
pp.rundcpp(net, init='flat')
print('converged', net.converged)
print('ext_grid res', net.res_ext_grid)
# compare flows
f_lines=net.res_line['p_from_mw'].values
f_trafos=net.res_trafo['p_hv_mw'].values
f=np.r_[f_lines, f_trafos]
lim=limits['normal_mw'].values
print('flow abs max', np.abs(f).max(), 'limit max', lim.max())
margin=lim - np.abs(f)
print('min margin', margin.min())
for k in range(len(f)):
    if margin[k] < -1e-6:
        print('VIOL', limits['branch_id'].iloc[k], f[k], lim[k])
# print binding branches (margin < 1e-3)
print('binding (margin<0.01):')
for k in range(len(f)):
    if margin[k] < 0.01:
        print(limits['branch_id'].iloc[k], 'flow', f[k], 'limit', lim[k], 'margin', margin[k])
# total generation
gen_total=net.gen.p_mw.sum()+net.sgen.p_mw.sum()+net.res_ext_grid.p_mw.iloc[0]
load_total=net.load.p_mw.sum()
print('gen_total', gen_total, 'load_total', load_total, 'diff', gen_total-load_total)
