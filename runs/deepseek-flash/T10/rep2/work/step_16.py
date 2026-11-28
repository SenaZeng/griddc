import numpy as np, scipy.sparse as sp
from scipy.optimize import linprog
b=np.load('bounds.npz'); Gup=b['Gup']; Glo=b['Glo']; T=len(Gup)
n=1+2*T
def di(t): return t
def zi(t): return T+t
rows=[];cols=[];vals=[];rhs=[]
r=0
def add(coefs, ub):
    global r
    for cc,v in coefs: rows.append(r); cols.append(cc); vals.append(v)
    rhs.append(ub); r+=1
for t in range(1,T+1):
    # x <= Gup - P : z_{t-1}-z_t + P <= Gup
    c=[(0,1.0),(zi(t),-1.0)]
    if t>1: c.append((zi(t-1),1.0))
    add(c, Gup[t-1])
    # x >= Glo - P : z_t - z_{t-1} - P <= -Glo
    c=[(0,-1.0),(zi(t),1.0)]
    if t>1: c.append((zi(t-1),-1.0))
    add(c, -Glo[t-1])
    c=[(0,-0.15),(di(t),1.0),(zi(t),-1.0)]
    if t>1: c.append((zi(t-1),1.0))
    add(c, 0.0)
    c=[(di(t),-1.0),(zi(t),1.0)]
    if t>1: c.append((zi(t-1),-1.0))
    add(c, 0.0)
    add([(0,-0.3),(di(t),1.0)], 0.0)
    add([(zi(t),1.0)]+[(di(s),-1.0) for s in range(max(1,t-5),t+1)],0.0)
add([(0,-0.001*T)]+[(di(t),1.0) for t in range(1,T+1)],0.0)
A=sp.coo_matrix((vals,(rows,cols)),shape=(r,n)).tocsr()
c=np.zeros(n); c[0]=-1.0
bounds=[(0,None)]+[(0,None)]*T+[(0,None)]*T
bounds[zi(T)]=(0,0)
res=linprog(c, A_ub=A, b_ub=np.array(rhs), bounds=bounds, method='highs', options={'primal_feasibility_tolerance':1e-9,'dual_feasibility_tolerance':1e-9})
print(res.status, res.message)
print('P=',-res.fun)
if res.x is not None:
    np.save('lp_res.npy', res.x)
    x=res.x
    d=x[1:T+1]; z=x[T+1:2*T+1]; P=x[0]
    print('P',P,'max d',d.max(),'sum d',d.sum(),'budget',0.001*T*P)
    print('r max', (d-np.concatenate([[0],z[:-1]])+z).max())
    idx=np.where(d>1e-6)[0]
    print('hours with d>0:', idx.size, idx[:20]+1, d[idx][:20])
