import numpy as np, json
from scipy.optimize import linprog
from scipy.sparse import lil_matrix, csr_matrix

z = np.load('coef.npz')
h=z['h']; lo=z['lo']; hi=z['hi']; T=len(h); P=158.4
eps=1e-4
hi_s = hi - eps
n=2*T
c=np.zeros(n); c[:T]=1.0
A=lil_matrix((4*T,n)); b=np.zeros(4*T)
for t in range(T):
    A[t,t]=-1; A[t,T+t]=1; b[t]=hi_s[t]-P
    A[T+t,t]=1; A[T+t,T+t]=-1; b[T+t]=P-lo[t]
    A[2*T+t,:t+1]=-1; A[2*T+t,T:T+t+1]=1
    if t-6>=0: A[3*T+t,:t-6+1]=1
    A[3*T+t,T:T+t+1]=-1
Aeq=csr_matrix(np.concatenate([np.ones(T),-np.ones(T)])[None,:])
res=linprog(c,A_ub=csr_matrix(A),b_ub=b,A_eq=Aeq,b_eq=[0],
            bounds=[(0,0.3*P)]*T+[(0,0.15*P)]*T,method='highs')
assert res.status==0
d=res.x[:T]; r=res.x[T:]
d[np.abs(d)<1e-10]=0; r[np.abs(r)<1e-10]=0
Pdc=P-d+r
C=np.cumsum(d); R=np.cumsum(r)
print('sum d', d.sum())
print('hi viol', (Pdc-hi).max(), 'lo viol', (lo-Pdc).max())
print('R<=C', (R-C).max(), 'C(t-6)<=R', min(R[t]-(C[t-6] if t>=6 else 0) for t in range(T)))
print('end backlog', C[-1]-R[-1])
# linear full check across all cases
cu=z['cases_u']; cv=z['cases_v']; cL=z['cases_L']; cm=z['cases_mask']
mv=-1e9
for ci in range(len(cu)):
    F = np.outer(h,cu[ci]) + np.outer(Pdc,cv[ci])
    v = (np.abs(F)-cL[ci])[np.broadcast_to(cm[ci],F.shape)]
    mv=max(mv,v.max())
print('max linear violation', mv)
json.dump({'d':[float(x) for x in d], 'r':[float(x) for x in r]}, open('answer.json','w'))
np.savez('plan.npz', d=d, r=r)
print('answer.json written')