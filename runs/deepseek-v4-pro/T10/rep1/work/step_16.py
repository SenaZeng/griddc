import numpy as np, pandas as pd, json
from scipy.sparse import coo_matrix
from scipy.optimize import linprog
import time

d=np.load('/work/coeff_orig.npz')
A=d['A']; B=d['B']; L0=float(d['L0'])
limits=pd.read_csv('limits.csv'); L=limits['normal_mw'].values.astype(float)
h=pd.read_csv('load_profile.csv')['h'].values.astype(float); T=len(h)
print('T', T)
Ymin=np.zeros(T); Ymax=np.zeros(T)
for t in range(T):
    ht=h[t]
    lo=-np.inf; hi=np.inf
    for k in range(len(A)):
        if abs(B[k])<1e-12:
            if abs(A[k]*ht) > L[k] + 1e-9:
                lo=np.inf; hi=-np.inf
            continue
        v1=(L[k]-A[k]*ht)/B[k]
        v2=(-L[k]-A[k]*ht)/B[k]
        lk=min(v1,v2); hk=max(v1,v2)
        if lk>lo: lo=lk
        if hk<hi: hi=hk
    if lo<0: lo=0.0
    Ymin[t]=lo; Ymax[t]=hi
print('Ymin max', Ymin.max(), 'Ymax min', Ymax.min())
print('infeasible', np.sum(Ymin>Ymax), 'negative Ymax', np.sum(Ymax<0))
rigid=Ymax.min()
print('rigid', rigid)
np.savez('/work/intervals_orig.npz', Ymin=Ymin, Ymax=Ymax, h=h)

# LP as before
eps=0.001
N=1+4*T
p_idx=0; d_start=1; r_start=1+T; C_start=1+2*T; R_start=1+3*T
rows=[]; cols=[]; data=[]; b_ub=[]
def add_row(coefs,b):
    r=len(b_ub)
    for j,v in coefs.items():
        if v!=0:
            rows.append(r); cols.append(j); data.append(v)
    b_ub.append(b)
for t in range(T):
    add_row({p_idx:1.0, d_start+t:-1.0, r_start+t:1.0}, Ymax[t])
    add_row({p_idx:-1.0, d_start+t:1.0, r_start+t:-1.0}, -Ymin[t])
    add_row({p_idx:-0.3, d_start+t:1.0}, 0.0)
    add_row({p_idx:-0.15, r_start+t:1.0}, 0.0)
    add_row({R_start+t:1.0, C_start+t:-1.0}, 0.0)
    if t>=6:
        add_row({R_start+t:-1.0, C_start+t-6:1.0}, 0.0)
    else:
        add_row({R_start+t:-1.0}, 0.0)
coefs={p_idx:-eps*T}
for t in range(T): coefs[d_start+t]=1.0
add_row(coefs,0.0)
m_ub=len(b_ub)
A_ub=coo_matrix((data,(rows,cols)), shape=(m_ub,N)).tocsr()
print('Aub', A_ub.shape, A_ub.nnz)

rows=[]; cols=[]; data=[]; b_eq=[]
def add_eq(coefs,b):
    r=len(b_eq)
    for j,v in coefs.items():
        if v!=0:
            rows.append(r); cols.append(j); data.append(v)
    b_eq.append(b)
for t in range(T):
    if t==0:
        add_eq({C_start+t:1.0, d_start+t:-1.0},0.0)
        add_eq({R_start+t:1.0, r_start+t:-1.0},0.0)
    else:
        add_eq({C_start+t:1.0, C_start+t-1:-1.0, d_start+t:-1.0},0.0)
        add_eq({R_start+t:1.0, R_start+t-1:-1.0, r_start+t:-1.0},0.0)
add_eq({R_start+T-1:1.0, C_start+T-1:-1.0},0.0)
m_eq=len(b_eq)
A_eq=coo_matrix((data,(rows,cols)), shape=(m_eq,N)).tocsr()
c=np.zeros(N); c[p_idx]=-1.0
bounds=[(0,None)]*N
start=time.time()
res=linprog(c,A_ub=A_ub,b_ub=np.array(b_ub),A_eq=A_eq,b_eq=np.array(b_eq),bounds=bounds,method='highs')
print('time',time.time()-start,'success',res.success,'P',-res.fun,'status',res.status,res.message)
if res.success:
    P=-res.fun
    x=res.x; d=x[d_start:d_start+T]; r=x[r_start:r_start+T]; C=x[C_start:C_start+T]; R=x[R_start:R_start+T]
    y=P-d+r
    print('max d/r', d.max(), r.max())
    print('sum d', d.sum(), 'epsPT', eps*P*T)
    print('y min max', y.min(), y.max())
    print('viol y low/high', (y<Ymin-1e-6).sum(), (y>Ymax+1e-6).sum())
    print('C-R min', (C-R).min(), 'final', C[-1]-R[-1])
    np.savez('/work/solution_flex_orig.npz', P=P,d=d,r=r,C=C,R=R,y=y,Ymin=Ymin,Ymax=Ymax)
    print('saved')
