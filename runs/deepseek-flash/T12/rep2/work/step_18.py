import numpy as np, pandas as pd
from scipy.optimize import linprog
b=np.load('bounds.npz'); lows=b['lows']; highs=b['highs']; T=len(lows); P=157.3
nvar=2*T+1; iP=2*T
def solve(phi=None):
    A=[];bu=[]
    # d_t - P phi <= 0
    for t in range(T):
        row=np.zeros(nvar); row[t]=1; row[iP]=-P; A.append(row); bu.append(0)
    for t in range(T):
        row=np.zeros(nvar); row[t]=-1; row[T+t]=1; A.append(row); bu.append(highs[t]-P)   # d-r >= P-hi
        row=np.zeros(nvar); row[t]=1; row[T+t]=-1; A.append(row); bu.append(P-lows[t])
        row=np.zeros(nvar); row[T+t]=1; A.append(row); bu.append(0.15*P)
        row=np.zeros(nvar); row[t]=1; row[T+t]=-1; A.append(row); bu.append(P)  # Pc>=0
    for t in range(T):
        row=np.zeros(nvar); row[:T][:t+1]=1; row[T:2*T][:t+1]=-1; A.append(row); bu.append(0)
        row=np.zeros(nvar); row[:T][:max(0,t-5)]=1; row[T:2*T][:t+1]=-1; A.append(row); bu.append(0)
    row=np.zeros(nvar); row[:T]=1; row[T:2*T]=-1; A.append(row); bu.append(0)
    Aeq=[];beq=[]
    row=np.zeros(nvar); row[:T]=-1; row[T:2*T]=1; Aeq.append(row); beq.append(0)  # sum r = sum d
    c=np.zeros(nvar); c[iP]=1
    bounds=[(0,None)]*T+[(0,0.15*P)]*T+[(0,1.5)]
    if phi is not None: bounds[iP]=(phi,phi)
    res=linprog(c,A_ub=np.array(A),b_ub=np.array(bu),A_eq=np.array(Aeq),b_eq=np.array(beq),bounds=bounds,method='highs')
    return res
r=solve()
print(r.status, r.message)
phi=r.x[iP]; print("phi =", phi, "phi*P =", phi*P)
d=r.x[:T]; rr=r.x[T:2*T]
print("max d/P", d.max()/P, "max r/P", rr.max()/P)
Pc=P-d+rr
print("Pc range", Pc.min(), Pc.max())
print("max deficit used", (P-Pc).max())
np.savez('sched.npz', d=d, r=rr, phi=phi)
print(pd.DataFrame({'t':np.arange(1,T+1),'hi':highs,'Pc':Pc,'d':d,'r':rr,'su':np.cumsum(d)-np.cumsum(rr)}).head(30).to_string())
