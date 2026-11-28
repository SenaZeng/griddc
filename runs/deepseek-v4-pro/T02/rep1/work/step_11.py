import pandapower as pp
import pandas as pd
import numpy as np
import json
from pathlib import Path
net=pp.from_json('network.json')
gens=pd.read_csv('generators.csv')
limits=pd.read_csv('limits.csv')
# construct rounded dispatch from LP solution
sol=json.load(open('lp_solution.json'))
disp=sol['dispatch'].copy()
# round all to 10 decimals? For now use exact LP values but with 10 decimals.
# Use L rounded to 414.7435, gen_2 83.7185.
for k in disp: disp[k]=round(disp[k], 10)
disp['gen_2']=83.7185
L=414.7435
print('sum check', sum(disp.values()), 2973.975+L)
# set
for j,row in gens.iterrows():
    gid=row['gen_id']; p=disp[gid]
    if gid.startswith('gen_'):
        idx=int(gid.split('_')[1]); net.gen.at[idx,'p_mw']=p
    elif gid.startswith('sgen_'):
        idx=int(gid.split('_')[1]); net.sgen.at[idx,'p_mw']=p
pp.create_load(net, bus=8, p_mw=L, q_mvar=0.0, name='datacenter')
pp.rundcpp(net, init='flat')
print('converged', net.converged)
f=np.r_[net.res_line['p_from_mw'].values, net.res_trafo['p_hv_mw'].values]
lim=limits['normal_mw'].values
margin=lim-np.abs(f)
print('min margin', margin.min())
for k in range(len(f)):
    if margin[k] < 0:
        print('VIOL', limits['branch_id'].iloc[k], f[k], lim[k], margin[k])
print('line_9', f[9], lim[9], margin[9])
print('ext', net.res_ext_grid)
