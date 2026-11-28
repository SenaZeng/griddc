import numpy as np, json, pandas as pd
import pandapower as pp
meta=json.load(open('model_meta.json')); d=np.load('model.npz')
units=meta['unit_ids']; L=meta['L']; branches=meta['branches']
gens=pd.read_csv('generators.csv').set_index('gen_id')
pmax=np.array([gens.at[u,'p_max_mw'] for u in units])
# try proportional dispatch
p = pmax/pmax.sum()*L
f = d['base_f']+d['base_A']@p
normal=np.array([b[2] for b in branches])
print('proportional dispatch base flows vs limits:')
for i,(et,idx,nm,em) in enumerate(branches):
    flag = 'VIOL' if abs(f[i])>nm else ''
    print(f'{et}_{idx}: {f[i]:8.2f} / {nm:8.2f} {flag}')
print('sum p', p.sum(), 'L', L)