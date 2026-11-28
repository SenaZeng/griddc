import numpy as np, json
from scipy.optimize import linprog
from scipy.sparse import lil_matrix, vstack

meta = json.load(open('model_meta.json'))
d = np.load('model.npz')
units = meta['unit_ids']; L = meta['L']
import pandas as pd
gens = pd.read_csv('generators.csv').set_index('gen_id')
pmax = np.array([gens.at[u,'p_max_mw'] for u in units])
n = len(units)
branches = meta['branches']
normal = np.array([b[2] for b in branches]); emerg = np.array([b[3] for b in branches])

rows=[]; rhs=[]
# base: |f + A p + aD D| <= normal
f,A,aD = d['base_f'], d['base_A'], d['base_D']
for sgn in (1,-1):
    M = np.hstack([sgn*A, sgn*aD[:,None]])
    rows.append(M); rhs.append(sgn*normal - sgn*f)
for b in branches:
    key=f'{b[0]}_{b[1]}'
    if key+'_f' not in d: continue
    f,A,aD = d[key+'_f'], d[key+'_A'], d[key+'_D']
    for sgn in (1,-1):
        M = np.hstack([sgn*A, sgn*aD[:,None]])
        rows.append(M); rhs.append(sgn*emerg - sgn*f)
Aub = np.vstack(rows); bub=np.concatenate(rhs)
# balance: sum p_all - D = L ; ext_grid_0 = L + D - sum(p)
Aeq = np.zeros((1,n+1)); Aeq[0,:n]=1; Aeq[0,n]=-1
beq=[L]
# ext_grid capacity: 0 <= L + D - sum p <= 197  -> sum p - D <= L ; -(sum p - D) <= 197 - L
Aext = np.zeros((2,n+1)); Aext[0,:n]=1; Aext[0,n]=-1; Aext[1]=-Aext[0]
bext = np.array([L, 197.0-L])
Aub = np.vstack([Aub,Aext]); bub=np.concatenate([bub,bext])
bounds = [(0,pm) for pm in pmax]+[(0,None)]
c = np.zeros(n+1); c[-1]=-1
res = linprog(c, A_ub=Aub, b_ub=bub, A_eq=Aeq, b_eq=beq, bounds=bounds, method='highs')
print(res.status, res.message)
D = res.x[-1]; p = res.x[:n]
print('D max =', D)
disp = {u: float(v) for u,v in zip(units,p)}
disp['ext_grid_0'] = L + D - p.sum()
print('ext_grid_0 =', disp['ext_grid_0'])
json.dump({'D':float(D),'dispatch':disp}, open('solution.json','w'))
for u,v in disp.items(): print(u, round(v,4), gens.at[u,'p_max_mw'])