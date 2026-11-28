import numpy as np
import scipy.sparse as sp
from scipy.optimize import linprog
import json, time

d=np.load('interval_bounds.npz')
LB=d['LB']; UB=d['UB']; h=d['h']; T=int(d['T']); L0=float(d['L0']); S=float(d['S'])
D=6
N=1+4*T
iP=0
id_=lambda t: 1+t
ir_=lambda t: 1+T+t
iC_=lambda t: 1+2*T+t
iR_=lambda t: 1+3*T+t

rows=[]; cols=[]; vals=[]; b_ub=[]
# helper
def add_ub(row, b):
    pass

# We'll build lists in blocks
# Block 1: d_t -0.3P <=0
for t in range(T):
    rows.append(len(b_ub)); cols.append(iP); vals.append(-0.3)
    rows.append(len(b_ub)); cols.append(id_(t)); vals.append(1.0)
    b_ub.append(0.0)
# Block 2: r_t -0.15P <=0
for t in range(T):
    rows.append(len(b_ub)); cols.append(iP); vals.append(-0.15)
    rows.append(len(b_ub)); cols.append(ir_(t)); vals.append(1.0)
    b_ub.append(0.0)
# Block 3: P - d + r <= UB_t
for t in range(T):
    rows.append(len(b_ub)); cols.append(iP); vals.append(1.0)
    rows.append(len(b_ub)); cols.append(id_(t)); vals.append(-1.0)
    rows.append(len(b_ub)); cols.append(ir_(t)); vals.append(1.0)
    b_ub.append(float(UB[t]))
# Block 4: -P + d - r <= -LB_t (q>=LB)
for t in range(T):
    rows.append(len(b_ub)); cols.append(iP); vals.append(-1.0)
    rows.append(len(b_ub)); cols.append(id_(t)); vals.append(1.0)
    rows.append(len(b_ub)); cols.append(ir_(t)); vals.append(-1.0)
    b_ub.append(float(-LB[t]))
# Block 5: -C_t + R_t <=0
for t in range(T):
    rows.append(len(b_ub)); cols.append(iC_(t)); vals.append(-1.0)
    rows.append(len(b_ub)); cols.append(iR_(t)); vals.append(1.0)
    b_ub.append(0.0)
# Block 6: age: -R_t + C_{t-D} <=0, t>=D
for t in range(D,T):
    rows.append(len(b_ub)); cols.append(iR_(t)); vals.append(-1.0)
    rows.append(len(b_ub)); cols.append(iC_(t-D)); vals.append(1.0)
    b_ub.append(0.0)
# Block 7: total C_{T-1} - 0.001*T*P <=0 -> -0.001T P + C_{T-1} <=0
rows.append(len(b_ub)); cols.append(iP); vals.append(-0.001*T)
rows.append(len(b_ub)); cols.append(iC_(T-1)); vals.append(1.0)
b_ub.append(0.0)
m_ub=len(b_ub)

A_ub=sp.coo_matrix((vals,(rows,cols)), shape=(m_ub,N)).tocsc()
print('A_ub', A_ub.shape, A_ub.nnz)

# Equality
erows=[]; ecols=[]; evals=[]; b_eq=[]
# C_t - C_{t-1} - d_t =0
for t in range(T):
    erows.append(len(b_eq)); ecols.append(iC_(t)); evals.append(1.0)
    if t>0:
        erows.append(len(b_eq)); ecols.append(iC_(t-1)); evals.append(-1.0)
    erows.append(len(b_eq)); ecols.append(id_(t)); evals.append(-1.0)
    b_eq.append(0.0)
# R_t - R_{t-1} - r_t =0
for t in range(T):
    erows.append(len(b_eq)); ecols.append(iR_(t)); evals.append(1.0)
    if t>0:
        erows.append(len(b_eq)); ecols.append(iR_(t-1)); evals.append(-1.0)
    erows.append(len(b_eq)); ecols.append(ir_(t)); evals.append(-1.0)
    b_eq.append(0.0)
# final C_T-1 - R_T-1 =0
erows.append(len(b_eq)); ecols.append(iC_(T-1)); evals.append(1.0)
erows.append(len(b_eq)); ecols.append(iR_(T-1)); evals.append(-1.0)
b_eq.append(0.0)
A_eq=sp.coo_matrix((evals,(erows,ecols)), shape=(len(b_eq),N)).tocsc()
print('A_eq', A_eq.shape, A_eq.nnz)

c=np.zeros(N); c[iP]=-1.0
bounds=[(0,None)]*N

start=time.time()
res=linprog(c, A_ub=A_ub, b_ub=np.array(b_ub), A_eq=A_eq, b_eq=np.array(b_eq),
            bounds=bounds, method='highs',
            options={'maxiter': 100000, 'dual_feasibility_tolerance': 1e-9, 'primal_feasibility_tolerance': 1e-9, 'time_limit': 300})
print('linprog time', time.time()-start)
print('success', res.success, 'status', res.status, 'message', res.message)
print('P', -res.fun if res.success else None)
print('x head', res.x[:5] if res.success else res.x[:5])
print('total d', res.x[1:1+T].sum() if res.success else None)
print('total r', res.x[1+T:1+2*T].sum() if res.success else None)
print('C_T', res.x[1+2*T+ T-1] if res.success else None)
# save solution maybe
if res.success:
    np.savez('lp_solution.npz', P=-res.fun, x=res.x, T=T)
