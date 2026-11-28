import numpy as np, pandas as pd
from scipy.optimize import linprog
dd = np.load('intervals.npz'); lo, hi = dd['lo'], dd['hi']
T=168; P=158.4
hi = hi - 1e-6   # tiny margin
nd = 2*T
# vars: d(0..T-1), r(0..T-1)
c = np.concatenate([np.ones(T), np.zeros(T)])
A_ub=[]; b_ub=[]
# r - d <= hi - P  (x <= hi)  ->  -d + r <= hi-P
for t in range(T):
    row=np.zeros(nd); row[t]=-1; row[T+t]=1; A_ub.append(row); b_ub.append(hi[t]-P)
# x >= 0: -(-d+r) <= P  -> d - r <= P
for t in range(T):
    row=np.zeros(nd); row[t]=1; row[T+t]=-1; A_ub.append(row); b_ub.append(P)
# R(t) <= C(t): sum(r-d) over s<=t <= 0
for t in range(T):
    row=np.zeros(nd); row[:t+1]=-1; row[T:T+t+1]=1; A_ub.append(row); b_ub.append(0.0)
A_eq=[]; b_eq=[]
# R(t) >= C(t-6): sum_{s<=t} r - sum_{s<=t-6} d >= 0 -> -sum r + sum d <= 0
for t in range(T):
    row=np.zeros(nd); row[T:T+t+1]=-1; row[:max(0,t-6+1)]=1; A_ub.append(row); b_ub.append(0.0)
# terminal R(T)=C(T)
row=np.zeros(nd); row[:T]=1; row[T:]=-1; A_eq.append(row); b_eq.append(0.0)
bounds=[(0,0.3*P)]*T+[(0,0.15*P)]*T
res = linprog(c, A_ub=np.array(A_ub), b_ub=np.array(b_ub), A_eq=np.array(A_eq), b_eq=np.array(b_eq), bounds=bounds, method='highs')
print(res.status, res.message, res.fun)
d = res.x[:T]; r=res.x[T:]
print('sum d', d.sum(), 'sum r', r.sum())
print('S', np.maximum(0,P-hi).sum())
x = P - d + r
print('x min', x.min(), 'max', x.max(), 'max viol hi', (x-hi).max(), 'max viol lo', -x.min())
print('d>0 hours', np.where(d>1e-9)[0])
print('r>0 hours', np.where(r>1e-9)[0])
np.savez('lp_sol.npz', d=d, r=r)
