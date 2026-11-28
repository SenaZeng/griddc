import numpy as np, pandas as pd
from scipy.optimize import linprog
from scipy.sparse import lil_matrix, csr_matrix

d = np.load('intervals.npz'); lo, hi = d['lo'], d['hi']
P=157.3; T=len(lo); D=6; beta=0.15

# variables: alpha (idx0), d_t (1..T), x_{t,s} for s in t..min(t+D,T)
xidx = {}
nv = 1+T
for t in range(T):
    for s in range(t, min(t+D, T-1)+1):
        xidx[(t,s)] = nv; nv+=1
print('nvars', nv)

rows=[]; cols=[]; vals=[]; bub=[]; rhs=[]
def add_row(entries, b):
    r=len(bub)
    for c,v in entries:
        rows.append(r); cols.append(c); vals.append(v)
    bub.append(b); rhs.append(b)

for t in range(T):
    dt = 1+t
    # d_t - P*alpha <= 0
    add_row([(dt,1.0),(0,-P)], 0.0)
    # d_t - sum_s x_{t,s} = 0  -> as two inequalities? use A_eq separately
# equality: d_t = sum x
er=[];ec=[];ev=[];beq=[]
for t in range(T):
    ent=[(1+t,1.0)]+[(xidx[(t,s)],-1.0) for s in range(t,min(t+D,T-1)+1)]
    r=len(beq)
    for c,v in ent: er.append(r);ec.append(c);ev.append(v)
    beq.append(0.0)

for s in range(T):
    xs=[(xidx[(t,s)],1.0) for t in range(max(0,s-D), s+1) if (t,s) in xidx]
    # r_s <= beta*P
    add_row(xs, beta*P)
    # p_s = P - d_s + r_s in [lo_s, hi_s]
    # -d_s + r_s <= hi_s - P
    add_row([(1+s,-1.0)]+xs, hi[s]-P)
    # d_s - r_s <= P - lo_s
    add_row([(1+s,1.0)]+[(c,-v) for c,v in xs], P-lo[s])

A_ub = csr_matrix((vals,(rows,cols)), shape=(len(bub),nv))
A_eq = csr_matrix((ev,(er,ec)), shape=(len(beq),nv))
c = np.zeros(nv); c[0]=1.0
bounds=[(0,1)]+[(0,None)]*(nv-1)
res = linprog(c, A_ub=A_ub, b_ub=np.array(bub), A_eq=A_eq, b_eq=np.array(beq), bounds=bounds, method='highs')
print(res.status, res.message)
alpha = res.x[0]
print('min alpha =', alpha)
dv = res.x[1:1+T]
print('max d_t/P', dv.max()/P, 'sum deferred', dv.sum())
# reconstruct p
r = np.zeros(T)
for (t,s),i in xidx.items(): r[s]+=res.x[i]
p = P - dv + r
print('p within intervals:', np.all(p>=lo-1e-6), np.all(p<=hi+1e-6))
print('max r', r.max(), 'cap', beta*P)
np.savez('lp_solution.npz', alpha=alpha, d=dv, r=r, p=p)