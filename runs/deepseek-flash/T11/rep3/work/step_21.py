import numpy as np, pandas as pd, json
from scipy.optimize import linprog
iv = np.load('intervals.npz'); lo,hi0 = iv['lo'],iv['hi']
T=168; P=158.4; eps=1e-6
hi = hi0 - 1e-4
c = np.concatenate([np.ones(T), np.zeros(T)])
A_ub=[]; b_ub=[]
for t in range(T):
    row=np.zeros(2*T); row[t]=-1; row[T+t]=1; A_ub.append(row); b_ub.append(hi[t]-P)   # x<=hi
for t in range(T):
    row=np.zeros(2*T); row[t]=1; row[T+t]=-1; A_ub.append(row); b_ub.append(P)          # x>=0
for t in range(T-1):
    row=np.zeros(2*T); row[:t+1]=-1; row[T:T+t+1]=1; A_ub.append(row); b_ub.append(-eps)  # R<=C-eps
for t in range(T):
    row=np.zeros(2*T); row[T:T+t+1]=-1; row[:max(0,t-6+1)]=1; A_ub.append(row); b_ub.append(-eps)  # R>=C(t-6)+eps
A_eq=np.zeros((1,2*T)); A_eq[0,:T]=1; A_eq[0,T:]=-1
res = linprog(c, A_ub=np.array(A_ub), b_ub=np.array(b_ub), A_eq=A_eq, b_eq=[0.0],
              bounds=[(0,0.3*P)]*T+[(0,0.15*P)]*T, method='highs')
print(res.status, res.fun)
d = res.x[:T]; r = res.x[T:]; x = P-d+r
C=np.cumsum(d); R=np.cumsum(r)
print('max R-C (t<T-1):', (R[:-1]-C[:-1]).max(), 'terminal R-C:', R[-1]-C[-1])
print('min R-C(t-6):', min(R[t]-(C[t-7] if t>=7 else 0) for t in range(T)))
print('x: min',x.min(),'max',x.max(),'max(x-hi)',(x-hi).max(), 'min d',d.min(),'max d',d.max(),'max r',r.max())
print('sum d', d.sum())
json.dump({'d':[float(v) for v in d],'r':[float(v) for v in r]}, open('answer.json','w'))
np.savez('final.npz', d=d, r=r, x=x, hi=hi0)
