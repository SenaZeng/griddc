import numpy as np, pandas as pd
from scipy.optimize import linprog
b=np.load('bounds.npz'); lows=b['lows']; highs=b['highs']; T=len(lows); P=157.3
s=np.load('sched.npz'); d=s['d']; r=s['r']; phi=float(s['phi'])
defi=P-highs
print("viol1 d-r>=P-hi:", (defi-(d-r)).max())
print("viol2 d-r<=P-lo:", ((d-r)-(P-lows)).max())
print("viol3 d-r<=P:", ((d-r)-P).max())
print("viol4 r<=", (r-0.15*P).max())
print("viol5 d<=phiP:", (d-phi*P).max())
C=np.cumsum(d); R=np.cumsum(r)
print("viol6 C(t-6)<=R:", max([ (C[t-6] if t>=6 else 0)-R[t] for t in range(T)]))
print("viol7 R<=C:", (R-C).max())
print("viol8 R(T)-C(T):", R[-1]-C[-1])
print("min d:",d.min(),"min r:",r.min())

# feasibility LP at given phi (independent formulation with s_t)
def feasible(phi, verbose=False):
    nvar=2*T+2  # d,r + C(T) and R(T)? use explicit cumulatives
    # vars: d_0..d_{T-1}, r_0..r_{T-1}, slack? Instead: use d,r and check via linprog min 0
    A=[];bu=[]
    for t in range(T):
        row=np.zeros(2*T); row[t]=-1; row[T+t]=1; A.append(row); bu.append(-(P-highs[t]))
        row=np.zeros(2*T); row[t]=1; row[T+t]=-1; A.append(row); bu.append(P-lows[t])
        row=np.zeros(2*T); row[t]=1; row[T+t]=-1; A.append(row); bu.append(P)
        row=np.zeros(2*T); row[T+t]=1; A.append(row); bu.append(0.15*P)
        row=np.zeros(2*T); row[t]=1; A.append(row); bu.append(phi*P)
        row=np.zeros(2*T); row[T:T+t+1]=1; row[:t+1]=-1; A.append(row); bu.append(0)
        row=np.zeros(2*T); row[:max(0,t-5)]=1; row[T:T+t+1]=-1; A.append(row); bu.append(0)
    Aeq=np.zeros((1,2*T)); Aeq[0,:T]=-1; Aeq[0,T:]=1
    res=linprog(np.zeros(2*T),A_ub=np.array(A),b_ub=np.array(bu),A_eq=Aeq,b_eq=[0],bounds=[(0,None)]*T+[(0,0.15*P)]*T,method='highs')
    return res.status
for f in [phi*0.999, phi, phi*1.001, 0.0398472840291, 0.05, 0.0567]:
    print(f, feasible(f))
