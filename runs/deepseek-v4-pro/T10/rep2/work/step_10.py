import numpy as np, pandas as pd
from scipy.sparse import csr_matrix
from scipy.optimize import linprog
import time, json

bounds = np.load('bounds.npz')
ub = bounds['ub']; lb = bounds['lb']; h = bounds['h']
T = len(ub)
eps = 0.001; phi=0.3; rho=0.15

# variables: 0 P, 1..T C_t, T+1..2T R_t
n = 1 + 2*T
c = np.zeros(n); c[0] = -1.0

rows=[]; cols=[]; vals=[]; b_ub=[]
def add(rowcols, rowvals, b):
    idx=len(b_ub)
    rows.extend([idx]*len(rowcols))
    cols.extend(rowcols); vals.extend(rowvals); b_ub.append(b)

def idxC(t): return 1 + (t-1)  # t 1..T
def idxR(t): return 1 + T + (t-1)

# Flow upper: P - C_t + C_{t-1} + R_t - R_{t-1} <= ub_t
for t in range(1, T+1):
    cc=[]; vv=[]
    cc.append(0); vv.append(1.0)
    cc.append(idxC(t)); vv.append(-1.0)
    if t>1:
        cc.append(idxC(t-1)); vv.append(1.0)
    cc.append(idxR(t)); vv.append(1.0)
    if t>1:
        cc.append(idxR(t-1)); vv.append(-1.0)
    add(cc, vv, ub[t-1])

# Flow lower: x >= lb_t -> -P + C_t - C_{t-1} - R_t + R_{t-1} <= -lb_t
for t in range(1, T+1):
    cc=[]; vv=[]
    cc.append(0); vv.append(-1.0)
    cc.append(idxC(t)); vv.append(1.0)
    if t>1:
        cc.append(idxC(t-1)); vv.append(-1.0)
    cc.append(idxR(t)); vv.append(-1.0)
    if t>1:
        cc.append(idxR(t-1)); vv.append(1.0)
    add(cc, vv, -lb[t-1])

# d_t <= phi P: C_t - C_{t-1} - phi P <= 0
for t in range(1, T+1):
    cc=[idxC(t), 0]; vv=[1.0, -phi]
    if t>1:
        cc.append(idxC(t-1)); vv.append(-1.0)
    add(cc, vv, 0.0)

# r_t <= rho P: R_t - R_{t-1} - rho P <=0
for t in range(1, T+1):
    cc=[idxR(t), 0]; vv=[1.0, -rho]
    if t>1:
        cc.append(idxR(t-1)); vv.append(-1.0)
    add(cc, vv, 0.0)

# monotonic C: C_{t-1} - C_t <=0
for t in range(2, T+1):
    add([idxC(t-1), idxC(t)], [1.0, -1.0], 0.0)
# monotonic R
for t in range(2, T+1):
    add([idxR(t-1), idxR(t)], [1.0, -1.0], 0.0)

# backlog R_t - C_t <=0
for t in range(1, T+1):
    add([idxR(t), idxC(t)], [1.0, -1.0], 0.0)

# delay: C_{t-6} - R_t <=0 for t>6
for t in range(7, T+1):
    add([idxC(t-6), idxR(t)], [1.0, -1.0], 0.0)

# total deferral: C_T - eps*T*P <=0
add([idxC(T), 0], [1.0, -eps*T], 0.0)

A_ub = csr_matrix((vals, (rows, cols)), shape=(len(b_ub), n))
print('A_ub shape', A_ub.shape, 'nnz', A_ub.nnz)

# equality C_T - R_T =0
A_eq = csr_matrix([[0]*n])
A_eq[0, idxC(T)] = 1.0
A_eq[0, idxR(T)] = -1.0
b_eq = np.array([0.0])

# bounds: P in [0, 400], C,R >=0. upper None.
bounds_list = [(0, 400.0)] + [(0, None)]*(2*T)
print('solving...')
t0=time.time()
res = linprog(c, A_ub=A_ub, b_ub=np.array(b_ub), A_eq=A_eq, b_eq=b_eq, bounds=bounds_list, method='highs')
print('time', time.time()-t0)
print('success', res.success, 'status', res.status, 'message', res.message)
print('P max', -res.fun if res.success else None)
print('x', res.x[:5])
# extract C/R if success
if res.success:
    P=res.x[0]
    C=res.x[1:1+T]; R=res.x[1+T:1+2*T]
    d=np.diff(np.concatenate(([0.0], C)))
    r=np.diff(np.concatenate(([0.0], R)))
    x=P-d+r
    print('P', P)
    print('d stats', d.min(), d.max(), d.sum())
    print('r stats', r.min(), r.max(), r.sum())
    print('sum d cap', eps*P*T)
    print('max x-ub', (x-ub).max())
    print('min x-lb', (x-lb).min())
    print('R<=C all', (R<=C+1e-7).all())
    print('delay all', (np.concatenate(([0]*6, C[:-6])) <= R + 1e-7).all())
    print('d <= .3P', (d<=phi*P+1e-6).all(), 'r<=', (r<=rho*P+1e-6).all())
    np.savez('lp_solution.npz', P=np.array([P]), C=C, R=R, d=d, r=r, x=x)
