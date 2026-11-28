import numpy as np, json
from scipy.optimize import linprog
from scipy.sparse import lil_matrix, csr_matrix

P=158.4; T=168; phi=0.3; rho=0.15; D=6
lo=np.load('lo.npy'); hi=np.load('hi.npy')
eps=1e-6; delta=1e-6
lo2=lo+eps; hi2=hi-eps
n=2*T
c=np.zeros(n); c[:T]=1.0
A=lil_matrix((4*T,n)); b=np.zeros(4*T); r_i=0
for t in range(T):
    A[r_i,t]=1; A[r_i,T+t]=-1; b[r_i]=P-lo2[t]; r_i+=1
for t in range(T):
    A[r_i,t]=-1; A[r_i,T+t]=1; b[r_i]=hi2[t]-P; r_i+=1
for t in range(T):
    for s in range(t+1):
        A[r_i,s]=-1; A[r_i,T+s]=1
    b[r_i]= 0.0 if t==T-1 else -delta; r_i+=1
for t in range(D,T):
    for s in range(t-D+1): A[r_i,s]=1
    for s in range(t+1): A[r_i,T+s]=-1
    b[r_i]=-delta; r_i+=1
Aub=csr_matrix(A[:r_i]); bub=b[:r_i]
Aeq=csr_matrix(np.hstack([-np.ones((1,T)),np.ones((1,T))])); beq=np.array([0.0])
bounds=[(0,phi*P)]*T+[(0,rho*P)]*T
resu=linprog(c,A_ub=Aub,b_ub=bub,A_eq=Aeq,b_eq=beq,bounds=bounds,method='highs')
print(resu.status, resu.fun)
d=np.round(resu.x[:T],8); r=np.round(resu.x[T:],8)
# fix final equality exactly after rounding
diff = d.sum()-r.sum()
r[T-1]=round(r[T-1]+diff,8)
x=P-d+r
C=np.cumsum(d); R=np.cumsum(r)
lag=np.array([C[t-D] if t>=D else 0.0 for t in range(T)])
print('sumd',d.sum(),'sumr',r.sum(),'final diff',d.sum()-r.sum())
print('max x-hi',np.max(x-hi),'max lo-x',np.max(lo-x))
print('max R-C (t<T)',np.max((R-C)[:T-1]),'max lag-R',np.max(lag-R))
print('bounds', d.min(),d.max(),r.min(),r.max())
np.save('d.npy',d); np.save('r.npy',r)
json.dump({'d':[float(v) for v in d],'r':[float(v) for v in r]}, open('answer.json','w'))
print('nonzero d hours', np.sum(d>0), 'nonzero r hours', np.sum(r>0))