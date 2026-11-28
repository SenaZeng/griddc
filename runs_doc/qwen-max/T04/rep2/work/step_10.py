import numpy as np, json, pandas as pd
from scipy.optimize import linprog
meta=json.load(open('model_meta.json')); d=np.load('model.npz')
units=meta['unit_ids']; L=meta['L']; branches=meta['branches']
gens=pd.read_csv('generators.csv').set_index('gen_id')
pmax=np.array([gens.at[u,'p_max_mw'] for u in units]); n=len(units)
normal=np.array([b[2] for b in branches]); emerg=np.array([b[3] for b in branches])

def elastic(keys_limits, Dfixed=0.0):
    rows=[];rhs=[];labels=[]
    for key,lim,tag in keys_limits:
        f,A,aD=d[key+'_f'],d[key+'_A'],d[key+'_D']
        for sgn in (1,-1):
            rows.append(np.hstack([sgn*A,sgn*aD[:,None]])); rhs.append(sgn*lim-sgn*f)
            labels += [f'{tag}_{b[0]}_{b[1]}_{"+" if sgn>0 else "-"}' for b in branches]
    Aub=np.vstack(rows);bub=np.concatenate(rhs);m=len(bub)
    Ael=np.hstack([Aub,-np.eye(m)])
    Aeq=np.zeros((1,n+1+m));Aeq[0,:n]=1;Aeq[0,n]=-1
    Aext=np.zeros((2,n+1+m));Aext[0,:n]=1;Aext[0,n]=-1;Aext[1]=-Aext[0]
    Aub2=np.vstack([Ael,Aext]);bub2=np.concatenate([bub,[L,197-L]])
    bounds=[(0,pm) for pm in pmax]+[(Dfixed,Dfixed)]+[(0,None)]*m
    c=np.zeros(n+1+m);c[n+1:]=1
    r=linprog(c,A_ub=Aub2,b_ub=bub2,A_eq=Aeq,b_eq=[L],bounds=bounds,method='highs')
    return r,labels

r,labels=elastic([('base',normal,'base')])
print('base only:',r.status,'viol',r.fun)
if r.fun>1e-6:
    s=r.x[n+1:]
    for i in np.argsort(-s)[:10]:
        if s[i]>1e-7: print(labels[i],s[i])
    print('p=',dict(zip(units,np.round(r.x[:n],2))))
