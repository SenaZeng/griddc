import numpy as np, scipy.sparse as sp
from scipy.optimize import linprog
import time
h=np.load('h_arr.npy'); hi=np.load('hi.npy'); lo=np.load('lo.npy')
T=len(h)
# variables: d(0..T-1), r(0..T-1), e(0..T-1), P  -> index
nd=T; nr=T; ne=T; iP=3*T
nvar=3*T+1
def idx_d(t): return t
def idx_r(t): return T+t
def idx_e(t): return 2*T+t
rows=[];cols=[];vals=[];b_ub=[]
r_i=0
# eq: e(t)-e(t-1)-d(t)+r(t)=0
eq_r=[];eq_c=[];eq_v=[]
for t in range(T):
    eq_r += [t,t,t]
    eq_c += [idx_e(t), idx_d(t), idx_r(t)]
    eq_v += [1.0,-1.0,1.0]
    if t>0:
        eq_r.append(t); eq_c.append(idx_e(t-1)); eq_v.append(-1.0)
eq_r.append(T); eq_c.append(idx_e(T-1)); eq_v.append(1.0)  # e(T)=0
A_eq=sp.coo_matrix((eq_v,(eq_r,eq_c)),shape=(T+1,nvar)).tocsr()
b_eq=np.zeros(T+1)

u_r=[];u_c=[];u_v=[]
row=0
RHS=[]
# P - d + r <= hi_t
for t in range(T):
    u_r += [row,row,row]; u_c += [iP, idx_d(t), idx_r(t)]; u_v += [1.0,-1.0,1.0]; RHS.append(hi[t]); row+=1
# d - r - P <= -lo_t
for t in range(T):
    u_r += [row,row,row]; u_c += [idx_d(t), idx_r(t), iP]; u_v += [1.0,-1.0,-1.0]; RHS.append(-lo[t]); row+=1
# e(t) - sum_{s=t-5..t} d_s <= 0   (t>=6 index-wise: hour t+1 >=7 -> index>=6)
for t in range(6,T):
    u_r.append(row); u_c.append(idx_e(t)); u_v.append(1.0)
    for s in range(t-5,t+1):
        u_r.append(row); u_c.append(idx_d(s)); u_v.append(-1.0)
    RHS.append(0.0); row+=1
# sum d - 0.001*T*P <= 0
for t in range(T):
    u_r.append(row); u_c.append(idx_d(t)); u_v.append(1.0)
u_r.append(row); u_c.append(iP); u_v.append(-0.001*T)
RHS.append(0.0); row+=1
# d(t) - 0.3P <= 0 ; r(t)-0.15P<=0
for t in range(T):
    u_r += [row,row]; u_c += [idx_d(t), iP]; u_v += [1.0,-0.3]; RHS.append(0.0); row+=1
for t in range(T):
    u_r += [row,row]; u_c += [idx_r(t), iP]; u_v += [1.0,-0.15]; RHS.append(0.0); row+=1
A_ub=sp.coo_matrix((u_v,(u_r,u_c)),shape=(row,nvar)).tocsr()
b_ub=np.array(RHS)
c=np.zeros(nvar); c[iP]=-1.0
bounds=[(0,None)]*(3*T)+[(0,None)]
t0=time.time()
res=linprog(c, A_ub=A_ub, b_ub=b_ub, A_eq=A_eq, b_eq=b_eq, bounds=bounds, method='highs')
print(time.time()-t0, res.status, res.message)
print('Pmax flex =', -res.fun)
np.save('res_x.npy', res.x)
