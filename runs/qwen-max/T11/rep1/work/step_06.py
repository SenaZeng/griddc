import numpy as np, json
from scipy.optimize import linprog
from scipy.sparse import lil_matrix, csr_matrix, vstack

z = np.load('coef.npz')
h=z['h']; lo=z['lo']; hi=z['hi']; T=len(h); P=158.4
phi=0.3; rho=0.15; D=6

# x = [d(T), r(T)]
n=2*T
c=np.zeros(n); c[:T]=1.0
rows=[]; rhs=[]
A=lil_matrix((4*T, n))
b=np.zeros(4*T)
for t in range(T):
    # -d_t + r_t <= hi_t - P
    A[t, t]=-1; A[t, T+t]=1; b[t]=hi[t]-P
    # d_t - r_t <= P - lo_t
    A[T+t, t]=1; A[T+t, T+t]=-1; b[T+t]=P-lo[t]
    # R(t)-C(t) <= 0
    A[2*T+t, :t+1]=-1; A[2*T+t, T:T+t+1]=1; b[2*T+t]=0
    # C(t-6)-R(t) <= 0
    if t-D>=0:
        A[3*T+t, :t-D+1]=1
    A[3*T+t, T:T+t+1]=-1; b[3*T+t]=0
Aeq=csr_matrix(np.concatenate([np.ones(T), -np.ones(T)])[None,:])
res=linprog(c, A_ub=csr_matrix(A), b_ub=b, A_eq=Aeq, b_eq=[0],
            bounds=[(0,phi*P)]*T+[(0,rho*P)]*T, method='highs')
print(res.status, res.message)
d=res.x[:T]; r=res.x[T:]
print('sum d =', d.sum(), 'sum r =', r.sum())
C=np.cumsum(d); R=np.cumsum(r)
print('max C-R', (C-R).max(), 'min R - C(t-6)', min(R[t]-(C[t-D] if t>=D else 0) for t in range(T)))
Pdc = P - d + r
print('Pdc min/max', Pdc.min(), Pdc.max())
print('viol hi', (Pdc-hi).max(), 'viol lo', (lo-Pdc).max())
np.savez('plan.npz', d=d, r=r)
print('d nonzero hours:', [(t+1, round(d[t],4)) for t in range(T) if d[t]>1e-7][:60])
print('r nonzero hours:', [(t+1, round(r[t],4)) for t in range(T) if r[t]>1e-7][:60])