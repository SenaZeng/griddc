import numpy as np, scipy.sparse as sp
from scipy.optimize import linprog
b=np.load('bounds2.npz'); Gup=b['Gup']; Glo=b['Glo']; T=len(Gup)
n=1+2*T
def di(t): return t
def zi(t): return T+t
rows=[];cols=[];vals=[];rhs=[];rl=[]
r=0
def add(coefs, ub):
    global r
    for cc,v in coefs: rows.append(r); cols.append(cc); vals.append(v)
    rhs.append(ub); rl.append(r); r+=1
for t in range(1,T+1):
    c=[(0,1.0),(zi(t),-1.0)]
    if t>1: c.append((zi(t-1),1.0))
    add(c, Gup[t-1])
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
print(res.status,res.message)
P=res.x[0]; x=res.x
d=x[1:T+1]; z=x[T+1:2*T+1]
r_=d-z+np.concatenate([[0.0],z[:-1]])
print('P',P,'sumd',d.sum(),'budget',0.001*T*P)
print('num hours d>1e-6',(d>1e-6).sum(),'max d',d.max(),'0.3P',0.3*P)
print('max r',r_.max(),'0.15P',0.15*P)
np.save('lp_res2.npy',res.x)
idx=np.where(d>1e-6)[0]
print(idx[:30]+1)
