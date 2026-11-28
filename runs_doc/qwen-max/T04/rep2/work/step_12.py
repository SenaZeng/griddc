import numpy as np, json, pandas as pd
from scipy.optimize import linprog
meta=json.load(open('model_meta.json')); d=np.load('model.npz')
units=meta['unit_ids']; L=meta['L']; branches=meta['branches']
gens=pd.read_csv('generators.csv').set_index('gen_id')
pmax=np.array([gens.at[u,'p_max_mw'] for u in units]); n=len(units)
normal=np.array([b[2] for b in branches])
f,A,aD=d['base_f'],d['base_A'],d['base_D']
rows=[];rhs=[]
for sgn in (1,-1):
    rows.append(np.hstack([sgn*A,sgn*aD[:,None]])); rhs.append(sgn*normal-sgn*f)
Aub=np.vstack(rows);bub=np.concatenate(rhs)
p=pmax/pmax.sum()*L
x=np.concatenate([p,[0.0]])
v=Aub@x-bub
print('max constraint residual at proportional:', v.max())
Aeq=np.zeros((1,n+1));Aeq[0,:n]=1;Aeq[0,n]=-1
Aext=np.zeros((2,n+1));Aext[0,:n]=1;Aext[0,n]=-1;Aext[1]=-Aext[0]
Aub2=np.vstack([Aub,Aext]);bub2=np.concatenate([bub,[L,197-L]])
r=linprog(np.zeros(n+1),A_ub=Aub2,b_ub=bub2,A_eq=Aeq,b_eq=[L],bounds=[(0,pm) for pm in pmax]+[(0,0)],method='highs')
print('feasibility base only:',r.status,r.message)