import numpy as np
from scipy.optimize import linprog
z=np.load('intervals.npz'); Lo,Hi,h=z['Lo'],z['Hi'],z['h']
T=len(h); P=157.3; rho=0.15
def feasible(phi, verbose=False):
    # vars: d0..dT-1, r0..rT-1
    n=2*T
    A=[];b=[]
    # p = P - d + r ; Lo <= p <= Hi
    for t in range(T):
        row=np.zeros(n); row[t]=-1; row[T+t]=1
        A.append(row); b.append(Hi[t]-P)
        A.append(-row); b.append(P-Lo[t])
        row2=np.zeros(n); row2[t]=1; row2[T+t]=-1
        A.append(row2); b.append(P)  # p>=0
    for t in range(T):
        # R(t) <= C(t):  sum r[0..t] - sum d[0..t] <= 0
        row=np.zeros(n); row[:t+1]=-1; row[T:T+t+1]=1
        A.append(row); b.append(0.0)
        # C(t-6) <= R(t): sum d[0..t-6] - sum r[0..t] <= 0
        if t-6>=0:
            row=np.zeros(n); row[:t-6+1]=1; row[T:T+t+1]=-1
            A.append(row); b.append(0.0)
    # final R(T)=C(T)
    row=np.zeros(n); row[:T]=-1; row[T:]=1
    A.append(row); b.append(0.0); A.append(-row); b.append(0.0)
    bounds=[(0,phi*P)]*T+[(0,rho*P)]*T
    res=linprog(np.zeros(n),A_ub=np.array(A),b_ub=np.array(b),bounds=bounds,method='highs')
    if verbose: print(res.status,res.message)
    return res.status==0, res
print(feasible(1.0,True))
print(feasible(0.0,True))
need=np.maximum(0.0,P-Hi)
print('max need',need.max(),'need hours',np.sum(need>1e-9), 'sum need', need.sum())
print('max Hi', Hi.max())