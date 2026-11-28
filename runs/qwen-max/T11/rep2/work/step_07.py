import numpy as np, json
from scipy.optimize import linprog
from scipy.sparse import lil_matrix, csr_matrix, vstack

P=158.4; T=168; phi=0.3; rho=0.15; D=6
lo=np.load('lo.npy'); hi=np.load('hi.npy')
eps=1e-7
lo2 = lo+eps; hi2 = hi-eps

n=2*T
c=np.zeros(n); c[:T]=1.0
rows=[]; rhs=[]
A=lil_matrix((2*T+2*T, n))
b=np.zeros(2*T+2*T)
r_i=0
# x_t >= lo: d_t - r_t <= P - lo
for t in range(T):
    A[r_i,t]=1; A[r_i,T+t]=-1; b[r_i]=P-lo2[t]; r_i+=1
# x_t <= hi: -d_t + r_t <= hi - P
for t in range(T):
    A[r_i,t]=-1; A[r_i,T+t]=1; b[r_i]=hi2[t]-P; r_i+=1
# R(t) <= C(t): sum_{s<=t}(r_s-d_s) <= 0
for t in range(T):
    for s in range(t+1):
        A[r_i,s]=-1; A[r_i,T+s]=1
    b[r_i]=0; r_i+=1
# C(t-6) <= R(t) for t>=7 (1-indexed): sum_{s<=t-6} d_s - sum_{s<=t} r_s <= 0
for t in range(D, T):
    for s in range(t-D+1):
        A[r_i,s]=1
    for s in range(t+1):
        A[r_i,T+s]=-1
    b[r_i]=0; r_i+=1
Aub=csr_matrix(A[:r_i]); bub=b[:r_i]
Aeq=csr_matrix(np.hstack([-np.ones((1,T)), np.ones((1,T))]))
beq=np.array([0.0])
bounds=[(0,phi*P)]*T+[(0,rho*P)]*T
resu=linprog(c, A_ub=Aub, b_ub=bub, A_eq=Aeq, b_eq=beq, bounds=bounds, method='highs')
print(resu.status, resu.message)
d=resu.x[:T]; r=resu.x[T:]
print('sum d =', d.sum(), 'sum r =', r.sum())
np.save('d.npy',d); np.save('r.npy',r)
x=P-d+r
print('x min/max', x.min(), x.max())
print('violation hi:', np.max(x-hi), 'violation lo:', np.max(lo-x))
C=np.cumsum(d); R=np.cumsum(r)
print('max R-C:', np.max(R-C))
lag=np.array([C[t-D] if t>=D else 0 for t in range(T)])
print('max lag-R:', np.max(lag-R))
print('d bounds ok', d.min()>=-1e-9, d.max()<=phi*P+1e-9, 'r bounds ok', r.min()>=-1e-9, r.max()<=rho*P+1e-9)