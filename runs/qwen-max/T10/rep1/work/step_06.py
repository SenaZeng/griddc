import numpy as np, json
from scipy import sparse
from scipy.optimize import linprog

d = np.load('sens.npz')
c,A,B,h,lim = d['c'],d['A'],d['B'],d['h'],d['lim']
T = len(h)
F = c[None,:] + h[:,None]*A[None,:]   # T x nbr
UB = np.full((T,len(A)), np.inf); LB = np.full((T,len(A)), -np.inf)
pos = B>1e-12; neg = B<-1e-12; zer = ~(pos|neg)
UB[:,pos] = (lim[pos]-F[:,pos])/B[pos]
LB[:,pos] = (-lim[pos]-F[:,pos])/B[pos]
UB[:,neg] = (-lim[neg]-F[:,neg])/B[neg]
LB[:,neg] = (lim[neg]-F[:,neg])/B[neg]
assert np.all(np.abs(F[:,zer])<=lim[zer]+1e-9)
hi = UB.min(axis=1); lo = np.maximum(0.0, LB.max(axis=1))
print('hi min/max', hi.min(), hi.max(), 'lo max', lo.max())
print('any lo>hi?', np.any(lo>hi+1e-9))
rigid = hi.min()
tmin = np.argmin(hi)
print('rigid P =', rigid, 'at hour', tmin+1, 'h=', h[tmin])
# which branch binds
l = np.argmin(UB[tmin]); print('binding branch', l, 'B=',B[l],'A=',A[l],'lim=',lim[l])
np.savez('bounds.npz', hi=hi, lo=lo)

# Flexible LP
phi, rho, D, eps = 0.3, 0.15, 6, 0.001
# x = [P, d_1..T, r_1..T, C_1..T, R_1..T]
n = 1+4*T
iP=0; id0=1; ir0=1+T; iC0=1+2*T; iR0=1+3*T
rows=[];cols=[];vals=[];ub=[];eq_rows=[];eq_cols=[];eq_vals=[];beq=[]
def add_row(entries, rhs):
    r=len(ub)
    for col,v in entries:
        rows.append(r);cols.append(col);vals.append(v)
    ub.append(rhs)
def add_eq(entries, rhs):
    r=len(beq)
    for col,v in entries:
        eq_rows.append(r);eq_cols.append(col);eq_vals.append(v)
    beq.append(rhs)
for t in range(T):
    dt=id0+t; rt=ir0+t; Ct=iC0+t; Rt=iR0+t
    # p bounds
    add_row([(iP,1),(dt,-1),(rt,1)], hi[t])
    add_row([(iP,-1),(dt,1),(rt,-1)], -lo[t])
    # d,r caps
    add_row([(dt,1),(iP,-phi)], 0.0)
    add_row([(rt,1),(iP,-rho)], 0.0)
    # cumulative recursion
    ent=[(Ct,1),(dt,-1)]
    if t>0: ent.append((iC0+t-1,-1))
    add_eq(ent,0.0)
    ent=[(Rt,1),(rt,-1)]
    if t>0: ent.append((iR0+t-1,-1))
    add_eq(ent,0.0)
    # R_t <= C_t ; R_t >= C_{t-6}
    add_row([(Rt,1),(Ct,-1)], 0.0)
    if t>=D:
        add_row([(iC0+t-D,1),(Rt,-1)], 0.0)
# total deferral
add_row([(iC0+T-1,1),(iP,-eps*T)], 0.0)
# terminal
add_eq([(iR0+T-1,1),(iC0+T-1,-1)], 0.0)

Aub = sparse.csr_matrix((vals,(rows,cols)), shape=(len(ub),n))
Aeq = sparse.csr_matrix((eq_vals,(eq_rows,eq_cols)), shape=(len(beq),n))
obj = np.zeros(n); obj[0]=-1.0
bounds=[(0,None)]*n
res = linprog(obj, A_ub=Aub, b_ub=np.array(ub), A_eq=Aeq, b_eq=np.array(beq),
              bounds=bounds, method='highs')
print(res.status, res.message)
P = res.x[0]
print('flexible P =', P)
dd = res.x[id0:id0+T]; rr = res.x[ir0:ir0+T]
print('sum d', dd.sum(), 'cap', eps*T*P, 'sum r', rr.sum())
print('max d', dd.max(), 'max r', rr.max())
json.dump({'value': float(P), 'rigid_value': float(rigid)}, open('answer.json','w'))
np.savez('lp_sol.npz', P=P, d=dd, r=rr)