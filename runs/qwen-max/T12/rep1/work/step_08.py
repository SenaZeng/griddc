import numpy as np, json
from scipy.optimize import linprog
from scipy.sparse import lil_matrix, vstack, csr_matrix

iv = np.load('intervals.npz'); lo, hi = iv['lo'], iv['hi']
task = json.load(open('task.json'))
P=task['P']; rho=task['rho']; D=task['D']; T=len(lo)
n = 2*T+1  # d, r, phi
c = np.zeros(n); c[-1]=1.0

rows=[]; rhs=[]
A = lil_matrix((4*T + 2*(T-1) + 1, n))
b = np.zeros(A.shape[0]); ri=0
# 1) d - r <= P - lo
for t in range(T):
    A[ri,t]=1; A[ri,T+t]=-1; b[ri]=P-lo[t]; ri+=1
# 2) -d + r <= hi - P
for t in range(T):
    A[ri,t]=-1; A[ri,T+t]=1; b[ri]=hi[t]-P; ri+=1
# 3) d_t - P*phi <= 0
for t in range(T):
    A[ri,t]=1; A[ri,-1]=-P; b[ri]=0; ri+=1
# 4) R(t)-C(t) <= 0
for t in range(T):
    for s in range(t+1):
        A[ri,s]=-1; A[ri,T+s]=1
    b[ri]=0; ri+=1
# 5) C(t-6)-R(t) <= 0 for t>=7 (1-indexed), i.e. t0>=6
for t in range(D,T):
    for s in range(t-D+1):
        A[ri,s]=1
    for s in range(t+1):
        A[ri,T+s]=-1
    b[ri]=0; ri+=1
# equality R(T)=C(T)
Aeq = lil_matrix((1,n))
for s in range(T):
    Aeq[0,s]=-1; Aeq[0,T+s]=1
beq=[0.0]
bounds=[(0,None)]*T + [(0,rho*P)]*T + [(0,1.0)]
res = linprog(c, A_ub=csr_matrix(A[:ri]), b_ub=b[:ri], A_eq=csr_matrix(Aeq), b_eq=beq,
              bounds=bounds, method='highs')
print(res.status, res.message)
phi = res.x[-1]
print('phi =', phi)
d = res.x[:T]; r = res.x[T:2*T]
draw = P - d + r
print('max d/P:', d.max()/P, 'max r:', r.max(), 'rho*P:', rho*P)
print('R(T)-C(T):', r.sum()-d.sum())
# check cumulative
C=np.cumsum(d); R=np.cumsum(r)
print('max R-C:', (R-C).max())
viol=0
for t in range(D,T):
    if C[t-D] - R[t] > 1e-7: viol+=1
print('delay violations:', viol)
print('draw within intervals:', np.all(draw>=lo-1e-7), np.all(draw<=hi+1e-7))
np.savez('solution.npz', d=d, r=r, phi=phi, draw=draw)
# print hours with activity
for t in range(T):
    if d[t]>1e-6 or r[t]>1e-6:
        print(t+1, 'h=',round(float(np.load('model.npz')['h'][t]),4), 'd=',round(d[t],4),'r=',round(r[t],4),'draw=',round(draw[t],4),'hi=',round(hi[t],4))