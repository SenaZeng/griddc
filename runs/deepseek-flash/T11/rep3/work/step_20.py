import numpy as np, pandas as pd, json
from scipy.optimize import linprog
iv = np.load('intervals.npz'); lo,hi0 = iv['lo'],iv['hi']
T=168; P=158.4
hi = hi0 - 1e-4
c = np.concatenate([np.ones(T), np.zeros(T)])
A_ub=[]; b_ub=[]
for t in range(T):
    row=np.zeros(2*T); row[t]=-1; row[T+t]=1; A_ub.append(row); b_ub.append(hi[t]-P)
for t in range(T):
    row=np.zeros(2*T); row[t]=1; row[T+t]=-1; A_ub.append(row); b_ub.append(P)
for t in range(T):
    row=np.zeros(2*T); row[:t+1]=-1; row[T:T+t+1]=1; A_ub.append(row); b_ub.append(0.0)
for t in range(T):
    row=np.zeros(2*T); row[T:T+t+1]=-1; row[:max(0,t-6+1)]=1; A_ub.append(row); b_ub.append(0.0)
A_eq=np.zeros((1,2*T)); A_eq[0,:T]=1; A_eq[0,T:]=-1
res = linprog(c, A_ub=np.array(A_ub), b_ub=np.array(b_ub), A_eq=A_eq, b_eq=[0.0],
              bounds=[(0,0.3*P)]*T+[(0,0.15*P)]*T, method='highs')
print(res.status, res.fun)
d = np.round(res.x[:T],6); r = np.round(res.x[T:],6)
x = P - d + r
# exact feasibility check with rounded values
print('sum d', d.sum())
print('d bounds ok', (d>=0).all(), (d<=0.3*P).all(), 'r bounds ok', (r>=0).all(), (r<=0.15*P).all())
C=np.cumsum(d); R=np.cumsum(r)
print('R<=C ok', (R<=C+1e-12).all())
ok=True
for t in range(T):
    c6 = C[t-7] if t-7>=0 else 0.0
    if R[t] < c6-1e-12: ok=False; print('deadline viol', t, R[t], c6)
print('deadline ok', ok, 'terminal', R[-1]-C[-1])
print('x range', x.min(), x.max(), 'max x-hi(orig)', (x-hi0).max())
print('d nonzero', (d>0).sum(), 'r nonzero', (r>0).sum())
json.dump({'d':[float(v) for v in d],'r':[float(v) for v in r]}, open('answer.json','w'))
np.savez('final.npz', d=d, r=r, x=x)
print(open('answer.json').read()[:300])
