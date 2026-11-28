import numpy as np
from scipy.optimize import linprog
b=np.load('bounds.npz'); lows=b['lows']; highs=b['highs']; T=len(lows); P=157.3
nvar=2*T+1; iU=2*T
A=[];bu=[]
for t in range(T):
    row=np.zeros(nvar); row[t]=1; row[iU]=-1; A.append(row); bu.append(0)     # d_t<=u
    row=np.zeros(nvar); row[t]=-1; row[T+t]=1; A.append(row); bu.append(highs[t]-P)
    row=np.zeros(nvar); row[t]=1; row[T+t]=-1; A.append(row); bu.append(P-lows[t])
    row=np.zeros(nvar); row[T+t]=1; A.append(row); bu.append(0.15*P)
    row=np.zeros(nvar); row[t]=1; row[T+t]=-1; A.append(row); bu.append(P)
    row=np.zeros(nvar); row[T:T+t+1]=1; row[:t+1]=-1; A.append(row); bu.append(0)
    row=np.zeros(nvar); row[:max(0,t-5)]=1; row[T:T+t+1]=-1; A.append(row); bu.append(0)
c=np.zeros(nvar); c[iU]=1
Aeq=np.zeros((1,nvar)); Aeq[0,:T]=-1; Aeq[0,T:2*T]=1
res=linprog(c,A_ub=np.array(A),b_ub=np.array(bu),A_eq=Aeq,b_eq=[0],
            bounds=[(0,None)]*T+[(0,0.15*P)]*T+[(0,None)],method='highs',options={'primal_feasibility_tolerance':1e-10,'dual_feasibility_tolerance':1e-10})
u=res.x[iU]; print(repr(u), "phi=",repr(u/P), res.status)
print("dmax",res.x[:T].max())
# sensitivity
for f in [1-1e-9,1+1e-9]:
    bb=[(0,None)]*T+[(0,0.15*P)]*T+[(0,None)]
    bb[iU]=(0,u*f)
    r2=linprog(np.zeros(nvar),A_ub=np.array(A),b_ub=np.array(bu),A_eq=Aeq,b_eq=[0],bounds=bb,method='highs')
    print(f, r2.status)
