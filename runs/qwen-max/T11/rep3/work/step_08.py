import numpy as np, json
from scipy.optimize import linprog
from scipy.sparse import lil_matrix

dat = np.load('bounds.npz'); xlo=dat['xlo']; xhi=dat['xhi']-1e-4
P=158.4; T=168; D=6; phi=0.3; rho=0.15
A = lil_matrix((2*T + T + (T-D), 2*T)); b=np.zeros(A.shape[0]); k=0
for t in range(T):
    A[k,t]=1; A[k,T+t]=-1; b[k]=P-xlo[t]; k+=1
    A[k,t]=-1; A[k,T+t]=1; b[k]=xhi[t]-P; k+=1
for t in range(T):
    for s in range(t+1): A[k,s]=-1; A[k,T+s]=1
    k+=1
for t in range(D,T):
    for s in range(t-D+1): A[k,s]=1
    for s in range(t+1): A[k,T+s]=-1
    k+=1
Aeq=lil_matrix((1,2*T)); Aeq[0,:T]=-1; Aeq[0,T:]=1
res=linprog(np.concatenate([np.ones(T),np.zeros(T)]), A_ub=A.tocsr(), b_ub=b,
            A_eq=Aeq.tocsr(), b_eq=[0.0], bounds=[(0,phi*P)]*T+[(0,rho*P)]*T, method='highs')
print(res.status, 'total deferral:', res.fun)
d=res.x[:T]; r=res.x[T:]
d[np.abs(d)<1e-12]=0; r[np.abs(r)<1e-12]=0
np.savez('plan.npz', d=d, r=r)
json.dump({'d':[float(v) for v in d],'r':[float(v) for v in r]}, open('answer.json','w'))
print('saved answer.json')