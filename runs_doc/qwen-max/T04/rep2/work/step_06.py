import numpy as np, json, pandas as pd
import pandapower as pp
from scipy.optimize import linprog

meta = json.load(open('model_meta.json'))
d = np.load('model.npz')
units = meta['unit_ids']; L = meta['L']
gens = pd.read_csv('generators.csv').set_index('gen_id')
pmax = np.array([gens.at[u,'p_max_mw'] for u in units])
n=len(units); branches=meta['branches']
normal=np.array([b[2] for b in branches]); emerg=np.array([b[3] for b in branches])

# verify linear model vs rundcpp for a random dispatch
rng=np.random.default_rng(0)
p = pmax*rng.uniform(0,1,n)
Dtest = 50.0
pext = L + Dtest - p.sum()
print('pext test', pext)
net = pp.from_json('network.json')
for u,v in zip(units,p):
    if u.startswith('gen_'): net.gen.at[int(u[4:]),'p_mw']=v
    else: net.sgen.at[int(u[5:]),'p_mw']=v
pp.create_load(net,bus=1,p_mw=Dtest)
pp.rundcpp(net)
ftrue=[]
for et,idx,_,_ in branches:
    ftrue.append(net.res_line.at[idx,'p_from_mw'] if et=='line' else net.res_trafo.at[idx,'p_hv_mw'])
ftrue=np.array(ftrue)
flin = d['base_f'] + d['base_A']@p + d['base_D']*Dtest
print('max err base', np.abs(ftrue-flin).max())
print('ext p from rundcpp', net.res_ext_grid.p_mw.iloc[0])
# check a contingency
net.line.at[3,'in_service']=False
pp.rundcpp(net)
ftrue=[]
for et,idx,_,_ in branches:
    if et=='line' and idx==3: ftrue.append(0.0); continue
    ftrue.append(net.res_line.at[idx,'p_from_mw'] if et=='line' else net.res_trafo.at[idx,'p_hv_mw'])
ftrue=np.array(ftrue)
flin = d['line_3_f'] + d['line_3_A']@p + d['line_3_D']*Dtest
err=np.abs(ftrue-flin); err[3]=0
print('max err line_3 cont', err.max())