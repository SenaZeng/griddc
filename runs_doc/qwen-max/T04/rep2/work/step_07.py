import numpy as np, json, pandas as pd
from scipy.optimize import linprog

meta = json.load(open('model_meta.json'))
d = np.load('model.npz')
units = meta['unit_ids']; L = meta['L']
gens = pd.read_csv('generators.csv').set_index('gen_id')
pmax = np.array([gens.at[u,'p_max_mw'] for u in units])
n=len(units); branches=meta['branches']
normal=np.array([b[2] for b in branches]); emerg=np.array([b[3] for b in branches])

rows=[]; rhs=[]; labels=[]
f,A,aD = d['base_f'], d['base_A'], d['base_D']
for sgn in (1,-1):
    rows.append(np.hstack([sgn*A, sgn*aD[:,None]])); rhs.append(sgn*normal-sgn*f)
    labels += [f'base_{b[0]}_{b[1]}_{"+" if sgn>0 else "-"}' for b in branches]
for b in branches:
    key=f'{b[0]}_{b[1]}'
    if key+'_f' not in d: continue
    f,A,aD = d[key+'_f'], d[key+'_A'], d[key+'_D']
    for sgn in (1,-1):
        rows.append(np.hstack([sgn*A, sgn*aD[:,None]])); rhs.append(sgn*emerg-sgn*f)
        labels += [f'cont_{key}_on_{b[0]}_{b[1]}_{"+" if sgn>0 else "-"}' for b in branches]
Aub=np.vstack(rows); bub=np.concatenate(rhs)
m=len(bub)
# elastic: add slack per row, minimize sum slacks, D fixed 0
Ael = np.hstack([Aub, -np.eye(m)])
Aeq=np.zeros((1,n+1+m)); Aeq[0,:n]=1; Aeq[0,n]=-1
beq=[L]
Aext=np.zeros((2,n+1+m)); Aext[0,:n]=1; Aext[0,n]=-1; Aext[1]=-Aext[0]
Aub2=np.vstack([Ael,Aext]); bub2=np.concatenate([bub,[L,197-L]])
bounds=[(0,pm) for pm in pmax]+[(0,0)]+[(0,None)]*m
c=np.zeros(n+1+m); c[n+1:]=1
res=linprog(c,A_ub=Aub2,b_ub=bub2,A_eq=Aeq,b_eq=beq,bounds=bounds,method='highs')
print(res.status, 'total violation', res.fun)
s=res.x[n+1:]
order=np.argsort(-s)
for i in order[:15]:
    if s[i]>1e-7: print(labels[i], round(s[i],3))