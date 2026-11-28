import pandas as pd, numpy as np
from scipy.optimize import linprog
res=pd.read_csv('q_bounds.csv')
P=158.4
T=len(res)
Qmin=np.maximum(P*0.7, res.lb.values)
Qmax=np.minimum(P*1.15, res.ub.values)
print(T, Qmin.min(), Qmax.max(), Qmax.min())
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
# C(t-6) <= R(t), t 0-based hour index; hour=t+1, hour>=7 => t>=6
for t in range(6,T):
    row=np.zeros(n)
    if t-5 > 0:
        row[:t-5] = 1  # d indices 0..t-6 (t-5 elements)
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
print('Qmin violation?', (q < Qmin-1e-9).any(), 'Qmax violation?', (q>Qmax+1e-9).any())
print('d max', d.max(), 'r max', r.max())
print('hours q<P', (q<P-1e-9).sum(), 'q>P', (q>P+1e-9).sum())
print('hours d>0', (d>1e-9).sum(), 'hours r>0', (r>1e-9).sum())
# Print all nonzero or q != P
df=pd.DataFrame({'hour':np.arange(1,T+1),'h':res.h.values,'q':q,'d':d,'r':r,'qmax':Qmax,'qmin':Qmin})
print(df[(df.d>1e-8)|(df.r>1e-8)].to_string())
np.savez('lp_solution.npz', d=d, r=r, q=q)
