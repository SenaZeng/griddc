import numpy as np, pandas as pd, json
from scipy.optimize import linprog
from scipy.sparse import csr_matrix
# Re-solve or load? Let's redo compact and check constraints.
T=168; P=157.3
qmin=np.load('qmin.npy'); qmax=np.load('qmax.npy'); qmin_eff=np.maximum(qmin,0)
n=2*T+1
lb=np.zeros(n); ub=np.full(n,np.inf); ub[0]=1; ub[1:1+T]=P; ub[1+T:1+2*T]=0.15*P
c=np.zeros(n); c[0]=1
rows=[];cols=[];vals=[];b=[]
def add(dic,rhs):
    for j,v in dic.items(): rows.append(len(b)); cols.append(j); vals.append(v)
    b.append(rhs)
for t in range(T): add({1+t:1.0,0:-P},0)
for t in range(T):
    d={}; 
    for s in range(t+1): d[1+T+s]=d.get(1+T+s,0)+1; d[1+s]=d.get(1+s,0)-1
    add(d,0)
for t in range(6,T):
    d={}
    for s in range(t-5): d[1+s]=d.get(1+s,0)+1
    for s in range(t+1): d[1+T+s]=d.get(1+T+s,0)-1
    add(d,0)
d={}
for s in range(T): d[1+s]=d.get(1+s,0)+1; d[1+T+s]=d.get(1+T+s,0)-1
add(d,0)
for t in range(T):
    add({1+t:-1.0,1+T+t:1.0},qmax[t]-P)
    add({1+t:1.0,1+T+t:-1.0},P-qmin_eff[t])
A=csr_matrix((vals,(rows,cols)),shape=(len(b),n))
res=linprog(c,A_ub=A,b_ub=np.array(b),bounds=list(zip(lb,ub)),method='highs')
phi=res.x[0]; d=res.x[1:1+T]; r=res.x[1+T:1+2*T]
C=np.cumsum(d); R=np.cumsum(r)
print('phi',phi)
print('d max',d.max(),'phiP',phi*P)
print('r max',r.max())
print('viol R<=C',np.where(R>C+1e-9)[0][:20])
print('viol deadline',np.where(np.concatenate([[0]*6, C[:-6]]) > R+1e-9)[0][:20])
print('final diff',C[-1]-R[-1])
print('d>0 hours', np.where(d>1e-9)[0])
print('r>0 hours', np.where(r>1e-9)[0])
print('d values', d[d>1e-9])
print('r values', r[r>1e-9])
q=P-d+r
print('q<P hours count', np.sum(q<P-1e-6))
print('q>P count', np.sum(q>P+1e-6))
print('qmax deficit hours', np.where(qmax<P-1e-6)[0])
