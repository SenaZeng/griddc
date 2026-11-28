import numpy as np, pandas as pd, scipy.sparse as sp, time
from scipy.optimize import linprog
ub=np.load('ub.npy'); lb=np.load('lb.npy'); T=len(ub)
iP=0; iD=1; iR=1+T; iC=1+2*T; iRN=1+3*T; nv=1+4*T
rows=[];cols=[];vals=[];rhs=[];r=0
def add(entries,b):
    global r
    for j,v in entries:
        rows.append(r); cols.append(j); vals.append(v)
    rhs.append(b); r+=1
for t in range(T):
    add([(iP,-0.3),(iD+t,1.0)],0.0)
    add([(iP,-0.15),(iRN+t,1.0)],0.0)
    add([(iP,1.0),(iD+t,-1.0),(iRN+t,1.0)],ub[t])
    add([(iP,-1.0),(iD+t,1.0),(iRN+t,-1.0)],-lb[t])
for t in range(T):
    e=[(iC+t,1.0)]
    if t>0: e.append((iC+t-1,-1.0))
    e.append((iD+t,-1.0)); add(e,0.0)
    e=[(iR+t,1.0)]
    if t>0: e.append((iR+t-1,-1.0))
    e.append((iRN+t,-1.0)); add(e,0.0)
for t in range(T):
    if t>=6: add([(iRN+t,-1.0),(iC+t-6,1.0)],0.0)   # C(t-6) <= R(t)
    add([(iRN+t,1.0),(iC+t,-1.0)],0.0)              # R(t) <= C(t)
add([(iP,-0.001*T)]+[(iD+t,1.0) for t in range(T)],0.0)
A=sp.coo_matrix((vals,(rows,cols)),shape=(r,nv)).tocsr()
b=np.array(rhs)
A_ub=A[:-1]; b_ub=b[:-1]; A_eq=A[-1:]; b_eq=b[-1:]
c=np.zeros(nv); c[iP]=-1.0
bounds=[(0,None)]*nv
t0=time.time()
res=linprog(c,A_ub=A_ub,b_ub=b_ub,A_eq=A_eq,b_eq=b_eq,bounds=bounds,method='highs')
print(time.time()-t0,res.status,res.message)
print("P*",-res.fun if res.status==0 else None)
if res.status==0:
    x=res.x; np.save('lpsol.npy',x)
    D=x[iD:iD+T]; R=x[iRN:iRN+T]; C=x[iC:iC+T]
    print("sum d",D.sum(),"0.001PT",0.001*x[iP]*T, "max need/P",(x[iP]-ub).max()/x[iP])
