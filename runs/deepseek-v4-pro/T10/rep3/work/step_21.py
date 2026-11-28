import numpy as np
import scipy.sparse as sp
from scipy.optimize import linprog
import time

d=np.load('interval_bounds.npz')
LB=d['LB']; UB=d['UB']; T=int(d['T']); D=6
N=1+4*T
iP=0
id_=lambda t: 1+t; ir_=lambda t: 1+T+t; iC_=lambda t: 1+2*T+t; iR_=lambda t: 1+3*T+t

def build(Pfix=None):
    rows=[]; cols=[]; vals=[]; b_ub=[]
    for t in range(T):
        rows += [len(b_ub), len(b_ub)]; cols += [iP, id_(t)]; vals += [-0.3, 1.0]; b_ub.append(0.0)
    for t in range(T):
        rows += [len(b_ub), len(b_ub)]; cols += [iP, ir_(t)]; vals += [-0.15, 1.0]; b_ub.append(0.0)
    for t in range(T):
        rows += [len(b_ub), len(b_ub), len(b_ub)]; cols += [iP, id_(t), ir_(t)]; vals += [1.0, -1.0, 1.0]; b_ub.append(float(UB[t]))
    for t in range(T):
        rows += [len(b_ub), len(b_ub), len(b_ub)]; cols += [iP, id_(t), ir_(t)]; vals += [-1.0, 1.0, -1.0]; b_ub.append(float(-LB[t]))
    for t in range(T):
        rows += [len(b_ub), len(b_ub)]; cols += [iC_(t), iR_(t)]; vals += [-1.0, 1.0]; b_ub.append(0.0)
    for t in range(D,T):
        rows += [len(b_ub), len(b_ub)]; cols += [iR_(t), iC_(t-D)]; vals += [-1.0, 1.0]; b_ub.append(0.0)
    rows += [len(b_ub), len(b_ub)]; cols += [iP, iC_(T-1)]; vals += [-0.001*T, 1.0]; b_ub.append(0.0)
    A_ub=sp.coo_matrix((vals,(rows,cols)), shape=(len(b_ub),N)).tocsc()
    erows=[]; ecols=[]; evals=[]; b_eq=[]
    for t in range(T):
        erows += [len(b_eq)]; ecols += [iC_(t)]; evals += [1.0]
        if t>0:
            erows += [len(b_eq)]; ecols += [iC_(t-1)]; evals += [-1.0]
        erows += [len(b_eq)]; ecols += [id_(t)]; evals += [-1.0]; b_eq.append(0.0)
    for t in range(T):
        erows += [len(b_eq)]; ecols += [iR_(t)]; evals += [1.0]
        if t>0:
            erows += [len(b_eq)]; ecols += [iR_(t-1)]; evals += [-1.0]
        erows += [len(b_eq)]; ecols += [ir_(t)]; evals += [-1.0]; b_eq.append(0.0)
    erows += [len(b_eq), len(b_eq)]; ecols += [iC_(T-1), iR_(T-1)]; evals += [1.0, -1.0]; b_eq.append(0.0)
    A_eq=sp.coo_matrix((evals,(erows,ecols)), shape=(len(b_eq),N)).tocsc()
    bounds=[(0,None)]*N
    if Pfix is not None:
        bounds[0]=(Pfix, Pfix)
    return A_ub, np.array(b_ub), A_eq, np.array(b_eq), bounds

A_ub,b_ub,A_eq,b_eq,bounds=build(None)
print('built', A_ub.shape, A_eq.shape)

for Ptest in [216.01609065738927, 216.02, 216.05, 216.1]:
    A_ub,b_ub,A_eq,b_eq,bounds=build(Ptest)
    c=np.zeros(N)
    start=time.time()
    res=linprog(c, A_ub=A_ub, b_ub=b_ub, A_eq=A_eq, b_eq=b_eq, bounds=bounds, method='highs',
                options={'primal_feasibility_tolerance':1e-10, 'dual_feasibility_tolerance':1e-10, 'time_limit':120})
    print('Pfix',Ptest,'success',res.success,'status',res.status,'msg',res.message.strip()[:80],'time',time.time()-start)
    if res.success:
        x=res.x; dsum=x[1:1+T].sum(); rsum=x[1+T:1+2*T].sum();
        print(' total d',dsum,'budget',0.001*Ptest*T)
