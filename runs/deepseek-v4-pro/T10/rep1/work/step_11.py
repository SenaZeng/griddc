import numpy as np, pandas as pd, json
from scipy.sparse import coo_matrix
from scipy.optimize import linprog
import time

inter=np.load('/work/intervals.npz')
Ymin=inter['Ymin']; Ymax=inter['Ymax']; h=inter['h']
T=len(Ymin)
eps=0.001
print('T',T)
N=1+4*T
p_idx=0
d_start=1
r_start=1+T
C_start=1+2*T
R_start=1+3*T
print('N',N)

# Build A_ub and b_ub as lists
rows=[]; cols=[]; data=[]; b_ub=[]
def add_row(coefs, b):
    r=len(b_ub)
    for j,v in coefs.items():
        if v!=0:
            rows.append(r); cols.append(j); data.append(v)
    b_ub.append(b)

for t in range(T):
    # y <= Ymax
    add_row({p_idx:1.0, d_start+t:-1.0, r_start+t:1.0}, Ymax[t])
    # y >= Ymin: -P + d - r <= -Ymin
    add_row({p_idx:-1.0, d_start+t:1.0, r_start+t:-1.0}, -Ymin[t])
    # d <= 0.3P: -0.3P + d <=0
    add_row({p_idx:-0.3, d_start+t:1.0}, 0.0)
    # r <= 0.15P
    add_row({p_idx:-0.15, r_start+t:1.0}, 0.0)
    # R_t - C_t <=0
    add_row({R_start+t:1.0, C_start+t:-1.0}, 0.0)
    # -R_t + C_{t-6} <=0
    if t >= 6:
        add_row({R_start+t:-1.0, C_start+t-6:1.0}, 0.0)
    else:
        add_row({R_start+t:-1.0}, 0.0)

# total deferred sum d - eps*T*P <=0
coefs={p_idx:-eps*T}
for t in range(T):
    coefs[d_start+t]=1.0
add_row(coefs, 0.0)

m_ub=len(b_ub)
A_ub=coo_matrix((data,(rows,cols)), shape=(m_ub,N)).tocsr()
print('A_ub shape', A_ub.shape, 'nnz', A_ub.nnz)

# equalities
rows=[]; cols=[]; data=[]; b_eq=[]
def add_eq(coefs,b):
    r=len(b_eq)
    for j,v in coefs.items():
        if v!=0:
            rows.append(r); cols.append(j); data.append(v)
    b_eq.append(b)

for t in range(T):
    if t==0:
        add_eq({C_start+t:1.0, d_start+t:-1.0}, 0.0)
        add_eq({R_start+t:1.0, r_start+t:-1.0}, 0.0)
    else:
        add_eq({C_start+t:1.0, C_start+t-1:-1.0, d_start+t:-1.0}, 0.0)
        add_eq({R_start+t:1.0, R_start+t-1:-1.0, r_start+t:-1.0}, 0.0)
# final R=C
add_eq({R_start+T-1:1.0, C_start+T-1:-1.0}, 0.0)
m_eq=len(b_eq)
A_eq=coo_matrix((data,(rows,cols)), shape=(m_eq,N)).tocsr()
print('A_eq shape', A_eq.shape, 'nnz', A_eq.nnz)

c=np.zeros(N)
c[p_idx]=-1.0
bounds=[(0,None)]*N  # P and all vars >=0
start=time.time()
res=linprog(c, A_ub=A_ub, b_ub=np.array(b_ub), A_eq=A_eq, b_eq=np.array(b_eq), bounds=bounds, method='highs')
print('time', time.time()-start)
print('success', res.success, 'status', res.status, 'message', res.message)
print('objective', res.fun, 'P', -res.fun)
print('rigid', Ymax.min())
if res.success:
    P=-res.fun
    x=res.x
    d=x[d_start:d_start+T]; r=x[r_start:r_start+T]
    C=x[C_start:C_start+T]; R=x[R_start:R_start+T]
    print('max d', d.max(), 'max r', r.max(), 'sum d', d.sum(), 'epsPT', eps*P*T)
    print('final C,R', C[-1], R[-1], 'diff', C[-1]-R[-1])
    print('C-R min', (C-R).min(), 'R-Cprev min?')
    # check y
    y=P - d + r
    print('y min/max', y.min(), y.max())
    print('viol y low', (y<Ymin-1e-6).sum(), 'high', (y>Ymax+1e-6).sum())
    print('sum y vs P*T', y.sum(), P*T)
    print('hours with d>0', (d>1e-7).sum(), 'r>0', (r>1e-7).sum())
    # save solution and P
    np.savez('/work/solution_flex.npz', P=P, d=d, r=r, C=C, R=R, y=y)
    print('saved')
