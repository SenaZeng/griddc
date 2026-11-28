import numpy as np, pandas as pd
from scipy.optimize import linprog
b=np.load('bounds.npz'); lows=b['lows']; highs=b['highs']; T=len(lows); P=157.3
def build(phi=None, extra_r=None):
    nvar=2*T+1; iP=2*T
    A=[];bu=[]
    for t in range(T):
        row=np.zeros(nvar); row[t]=1; row[iP]=-P; A.append(row); bu.append(0)      # d<=phi P
    for t in range(T):
        A.append(np.eye(1,nvar,t)[0]*-1 + np.eye(1,nvar,T+t)[0]); bu.append(highs[t]-P)  # d-r>=P-hi
        A.append(np.eye(1,nvar,t)[0] - np.eye(1,nvar,T+t)[0]); bu.append(P-lows[t])       # d-r<=P-lo
        A.append(np.eye(1,nvar,T+t)[0]); bu.append(0.15*P)
        A.append(np.eye(1,nvar,t)[0] - np.eye(1,nvar,T+t)[0]); bu.append(P)               # Pc>=0
    for t in range(T):
        # R(t+1) <= C(t+1)
        row=np.zeros(nvar); row[T:T+t+1]=1; row[:t+1]=-1; A.append(row); bu.append(0)
        # R(t+1) >= C(t-5)  i.e. sum d[0:t-5]
        row=np.zeros(nvar); row[:max(0,t-5)]=1; row[T:T+t+1]=-1; A.append(row); bu.append(0)
    c=np.zeros(nvar); c[iP]=1
    bounds=[(0,None)]*T+[(0,0.15*P)]*T+[(0,1.5)]
    Aeq=np.zeros((1,nvar)); Aeq[0,:T]=-1; Aeq[0,T:2*T]=1
    if phi is not None: bounds[iP]=(phi,phi)
    res=linprog(c,A_ub=np.array(A),b_ub=np.array(bu),A_eq=Aeq,b_eq=[0],bounds=bounds,method='highs')
    return res
r=build()
print(r.status,r.message)
phi=r.x[2*T]; d=r.x[:T]; rr=r.x[T:2*T]; Pc=P-d+rr
C=np.cumsum(d); R=np.cumsum(rr)
print("phi",phi,"dmax",d.max(),"rmax",rr.max())
print("check R<=C:",np.max(R-C), " check R>=C(t-6):", np.min([R[t]-(C[t-6] if t>=6 else 0) for t in range(T)]))
print("Pc range",Pc.min(),Pc.max(), "min Pc-P", (Pc-P).min())
np.savez('sched.npz',d=d,r=rr,phi=phi)
print(pd.DataFrame({'t':np.arange(1,T+1),'h':b['h'],'hi':highs.round(2),'Pc':Pc.round(3),'d':d.round(3),'r':rr.round(3),'C':C.round(2),'R':R.round(2)}).to_string())
