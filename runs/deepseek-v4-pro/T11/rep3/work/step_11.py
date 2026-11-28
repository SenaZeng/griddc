import pandas as pd, numpy as np
from scipy.optimize import linprog
res=pd.read_csv('q_bounds.csv')
T=len(res)
P=158.4
Qmin=res.q_min.values
Qmax=res.q_max.values
# LP variable order d[0..T-1], r[0..T-1]
n=2*T
c=np.zeros(n)
c[:T]=1.0
bounds=[]
for t in range(T):
    bounds.append((0,0.3*P))
for t in range(T):
    bounds.append((0,0.15*P))
A=[]; b=[]
# q constraints
for t in range(T):
    row=np.zeros(n); row[t]=1; row[T+t]=-1; A.append(row); b.append(P-Qmin[t]) # d-r <= P-Qmin
for t in range(T):
    row=np.zeros(n); row[t]=-1; row[T+t]=1; A.append(row); b.append(Qmax[t]-P) # -d+r <= Qmax-P
# R(t) <= C(t)
for t in range(T):
    row=np.zeros(n); row[:t+1]=-1; row[T:T+t+1]=1; A.append(row); b.append(0)
# C(t-6) <= R(t), t>=6 (1-based t>=7)
for t in range(6,T): # t is 0-based hour index, hour=t+1; condition hour-6 = t+1-6=t-5 >=1? 
    # need hour>=7 => t>=6
    # sum d_i for i=1..hour-6, i 0-based <= t-5? Wait hour= t+1. hour-6 = t-5. Sum i=1..t-5 -> 0-based indices 0..t-6? if t=6 hour7, hour-6=1 => sum d_1 only => index 0.
    row=np.zeros(n)
    # d indices 0 .. t-6 inclusive? count t-5. For t=6, indices 0..0 => range(0,1)=0..0. range(t-5) = range(1). good.
    if t-5 > 0:
        row[:t-5] = 1
    row[T:T+t+1] = -1
    A.append(row); b.append(0)
# R(T)=C(T)
row=np.zeros(n); row[:T]=-1; row[T:]=1; A.append(row); b.append(0)
Aeq=[row]; beq=[0]
resLP=linprog(c, A_ub=np.array(A), b_ub=np.array(b), A_eq=np.array(Aeq), b_eq=np.array(beq), bounds=bounds, method='highs')
print('success', resLP.success, resLP.message)
print('objective', resLP.fun)
d=resLP.x[:T]; r=resLP.x[T:]
print('sum d', d.sum(), 'sum r', r.sum())
q=P - d + r
print('q min/max actual', q.min(), q.max())
print('Qmin max over?', (q < Qmin-1e-9).any(), 'Qmax over?', (q>Qmax+1e-9).any())
print('d max', d.max(), 'r max', r.max())
print('q deviations from P: surplus hours count', (q>P+1e-9).sum(), 'deficit hours', (q<P-1e-9).sum())
print('hours q<P with q_max<P?', (q<P-1e-9).sum())
print('hours d>0', (d>1e-9).sum(), 'hours r>0', (r>1e-9).sum())
print('first 20 q,d,r:')
for i in range(20):
    print(i+1, f'q={q[i]:.6f}', f'd={d[i]:.6f}', f'r={r[i]:.6f}')
np.savez('lp_solution.npz', d=d, r=r, q=q)
