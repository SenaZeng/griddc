src = r'''
import numpy as np, pandas as pd, pickle
from scipy.optimize import linprog
lo=np.load('lo.npy'); hi=np.load('hi.npy'); P=158.4; T=168
phi=0.3; rho=0.15; D=6
# vars: [d(0..T-1), r(0..T-1)]
c=np.zeros(2*T); c[:T]=1.0
A=[]; b=[]
# per-hour: -d + r <= hi-P  ; d - r <= P - lo
for t in range(T):
    row=np.zeros(2*T); row[t]=-1; row[T+t]=1; A.append(row); b.append(hi[t]-P)
    row=np.zeros(2*T); row[t]=1; row[T+t]=-1; A.append(row); b.append(P-lo[t])
# bounds on d,r via bounds arg
bounds=[(0,phi*P)]*T+[(0,rho*P)]*T
# C(t-D) <= R(t):  sum_{s<=t-D} d_s - sum_{s<=t} r_s <= 0
# R(t) <= C(t): sum_{s<=t} r_s - sum_{s<=t} d_s <= 0
for t in range(T):
    row=np.zeros(2*T); row[T:T+t+1]=1; row[0:t+1]-=1; A.append(row); b.append(0)
    if t-D>=0:
        row=np.zeros(2*T); row[0:t-D+1]=1; row[T:T+t+1]-=1; A.append(row); b.append(0)
# equality sum r = sum d
Aeq=np.zeros((1,2*T)); Aeq[0,:T]=1; Aeq[0,T:]=-1
res=linprog(c, A_ub=np.array(A), b_ub=np.array(b), A_eq=Aeq, b_eq=[0], bounds=bounds, method='highs')
print(res.status, res.message, 'obj=', res.fun)
if res.status==0:
    d=res.x[:T]; r=res.x[T:]
    np.save('d_raw.npy',d); np.save('r_raw.npy',r)
    print('sum d', d.sum(), 'sum r', r.sum())
    print('d>0 hours', np.sum(d>1e-9), 'r>0 hours', np.sum(r>1e-9))
    both=np.sum((d>1e-9)&(r>1e-9)); print('both>0', both)
    x=P-d+r
    print('x range', x.min(), x.max())
    print('max d', d.max(), 'max r', r.max())
'''
open('lp.py','w').write(src); exec(compile(src,'lp.py','exec'))
