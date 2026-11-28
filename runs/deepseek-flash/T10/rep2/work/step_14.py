import numpy as np, scipy.sparse as sp
from scipy.optimize import linprog
b=np.load('bounds.npz'); Gup=b['Gup']; Glo=b['Glo']; T=len(Gup)
# vars: P=0, d=1..T, z=T+1..2T
n=1+2*T
def di(t): return t          # d_t index for t=1..T
def zi(t): return T+t
rows=[];cols=[];vals=[];rhs=[];lo=[];hi=[]
r=0
def add(coefs, ub, lb=-np.inf):
    global r
    for c,v in coefs: rows.append(r); cols.append(c); vals.append(v)
    rhs.append(ub); lo.append(lb); r+=1
for t in range(1,T+1):
    # A: z_{t-1}-z_t - P <= Gup
    c=[(0,-1.0),(zi(t),-1.0)]
    if t>1: c.append((zi(t-1),1.0))
    add(c, Gup[t-1])
    # B: z_t - z_{t-1} - P <= -Glo
    c=[(0,-1.0),(zi(t),1.0)]
    if t>1: c.append((zi(t-1),-1.0))
    add(c, -Glo[t-1])
    # C: d - z_t + z_{t-1} -0.15P <= 0
    c=[(0,-0.15),(di(t),1.0),(zi(t),-1.0)]
    if t>1: c.append((zi(t-1),1.0))
    add(c, 0.0)
    # D: -d + z_t - z_{t-1} <= 0
    c=[(di(t),-1.0),(zi(t),1.0)]
    if t>1: c.append((zi(t-1),-1.0))
    add(c, 0.0)
    # E: d - 0.3P <= 0
    add([(0,-0.3),(di(t),1.0)], 0.0)
    # F: z_t - sum_{s=t-5..t} d_s <= 0
    c=[(zi(t),1.0)]+[(di(s),-1.0) for s in range(max(1,t-5),t+1)]
    add(c,0.0)
# G: sum d - 0.001*T*P <=0
add([(0,-0.001*T)]+[(di(t),1.0) for t in range(1,T+1)],0.0)
A=sp.coo_matrix((vals,(rows,cols)),shape=(r,n)).tocsr()
print(A.shape, A.nnz)
c=np.zeros(n); c[0]=-1.0
bounds=[(0,None)]+[(0,None)]*T+[(0,None)]*T
# z_T = 0
bounds[zi(T)]=(0,0)
res=linprog(c, A_ub=A, b_ub=np.array(rhs), bounds=bounds, method='highs')
print(res.status, res.message, 'P=',-res.fun)
np.save('lp_res.npy', res.x)
