import numpy as np, json, pandas as pd
from scipy.optimize import linprog
meta=json.load(open('model_meta.json')); d=np.load('model.npz')
units=meta['unit_ids']; L=meta['L']; branches=meta['branches']
gens=pd.read_csv('generators.csv').set_index('gen_id')
pmax=np.array([gens.at[u,'p_max_mw'] for u in units]); n=len(units)
normal=np.array([b[2] for b in branches]); emerg=np.array([b[3] for b in branches])

rows=[];rhs=[];labels=[]
def add(key,lim,tag):
    f,A,aD=d[key+'_f'],d[key+'_A'],d[key+'_D']
    for sgn in (1,-1):
        rows.append(np.hstack([sgn*A,sgn*aD[:,None]])); rhs.append(lim-sgn*f)
        labels.extend([f'{tag}|{b[0]}_{b[1]}|{"+" if sgn>0 else "-"}' for b in branches])
add('base',normal,'base')
for b in branches:
    key=f'{b[0]}_{b[1]}'
    if key+'_f' in d: add(key,emerg,'cont_'+key)
Aub=np.vstack(rows);bub=np.concatenate(rhs)
Aeq=np.zeros((1,n+1));Aeq[0,:n]=1;Aeq[0,n]=-1
Aext=np.zeros((2,n+1));Aext[0,:n]=1;Aext[0,n]=-1;Aext[1]=-Aext[0]
Aub=np.vstack([Aub,Aext]);bub=np.concatenate([bub,[L,197-L]])
labels += ['ext>=0','ext<=197']
c=np.zeros(n+1);c[-1]=-1
res=linprog(c,A_ub=Aub,b_ub=bub,A_eq=Aeq,b_eq=[L],bounds=[(0,pm) for pm in pmax]+[(0,None)],method='highs')
print(res.status,res.message)
D=res.x[-1];p=res.x[:n]
print('MAX D =',D)
disp={u:float(v) for u,v in zip(units,p)}
disp['ext_grid_0']=float(L+D-p.sum())
json.dump({'D':float(D),'dispatch':disp},open('solution.json','w'))
for u,v in disp.items(): print(u,round(v,4),'/',gens.at[u,'p_max_mw'])
# active constraints
sl=bub-Aub@res.x
for i in np.argsort(sl)[:12]: print('tight:',labels[i],round(sl[i],6))