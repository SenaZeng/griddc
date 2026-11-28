import numpy as np
from scipy.optimize import linprog
z=np.load('intervals.npz'); Lo,Hi,h=z['Lo'],z['Hi'],z['h']
T=len(h); P=157.3; rho=0.15
def build():
    A=[];b=[]
    for t in range(T):
        row=np.zeros(2*T); row[t]=-1; row[T+t]=1
        A.append(row); b.append(Hi[t]-P)
        A.append(-row); b.append(P-Lo[t])
        A.append(row.copy()); b.append(P)
    for t in range(T):
        row=np.zeros(2*T); row[:t+1]=-1; row[T:T+t+1]=1
        A.append(row); b.append(0.0)
        if t-6>=0:
            row=np.zeros(2*T); row[:t-6+1]=1; row[T:T+t+1]=-1
            A.append(row); b.append(0.0)
    row=np.zeros(2*T); row[:T]=-1; row[T:]=1
    A.append(row); b.append(0.0); A.append(-row); b.append(0.0)
    return np.array(A),np.array(b)
A,b=build()
def feasible(phi):
    bounds=[(0,phi*P)]*T+[(0,rho*P)]*T
    r=linprog(np.zeros(2*T),A_ub=A,b_ub=b,bounds=bounds,method='highs')
    return r.status==0
lo,hi=0.0,1.0
for _ in range(50):
    mid=(lo+hi)/2
    if feasible(mid): hi=mid
    else: lo=mid
    if hi-lo<1e-10: break
print(lo,hi,hi/P)
print(feasible(hi),feasible(lo))