import numpy as np, json, pandas as pd
import pandapower as pp
meta=json.load(open('model_meta.json')); d=np.load('model.npz')
units=meta['unit_ids']; L=meta['L']; branches=meta['branches']
gens=pd.read_csv('generators.csv').set_index('gen_id')
pmax=np.array([gens.at[u,'p_max_mw'] for u in units])
rng=np.random.default_rng(1)
p=pmax*rng.uniform(0,1,len(units)); Dtest=0.0
net=pp.from_json('network.json')
for u,v in zip(units,p):
    if u.startswith('gen_'): net.gen.at[int(u[4:]),'p_mw']=v
    else: net.sgen.at[int(u[5:]),'p_mw']=v
net.line.at[23,'in_service']=False
pp.rundcpp(net)
ftrue=np.array([net.res_line.at[idx,'p_from_mw'] if et=='line' else net.res_trafo.at[idx,'p_hv_mw'] for et,idx,_,_ in branches])
flin=d['cont' if False else 'line_23_f']+d['line_23_A']@p+d['line_23_D']*Dtest
err=np.abs(ftrue-flin)
print('max err', err.max(), 'at', np.argmax(err))
print('ref flows line_23 case:', np.round(d['line_23_f'],1))
print('true flows:', np.round(ftrue,1))
print('ext p', net.res_ext_grid.p_mw.iloc[0], 'expected', L-p.sum())