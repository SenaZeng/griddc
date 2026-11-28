import pandas as pd, numpy as np
from scipy.optimize import linprog
lp=pd.read_csv('load_profile.csv'); h=lp.h.values; T=len(h)
Smin=np.load('Smin.npy'); Smax=np.load('Smax.npy'); Ltot=2707.5; Pmax_tot=3405.0
def feasible(P):
    n=2*T
    def di(t): return t
    def ri(t): return T+t
    A=[];b=[]
    for t in range(T):
        row=np.zeros(n); row[di(t)]=-1; row[ri(t)]=1   # S = hL+P-d+r
        A.append(row.copy()); b.append(min(Smax[t],Pmax_tot)-h[t]*Ltot-P)   # -d+r <= Smax-hL-P
        row2=np.zeros(n); row2[di(t)]=1; row2[ri(t)]=-1
        A.append(row2); b.append(h[t]*Ltot+P-Smin[t])     # d-r <= hL+P-Smin
        A.append(row2.copy()); b.append(P)                # d-r <= P  (pdc>=0)
        r2=np.zeros(n); r2[di(t)]=1; A.append(r2); b.append(0.3*P)
        r3=np.zeros(n); r3[ri(t)]=1; A.append(r3); b.append(0.15*P)
    for t in range(T):
        row=np.zeros(n)
        for s in range(t+1): row[ri(s)]+=1; row[di(s)]-=1
        A.append(row); b.append(0.0)
        row=np.zeros(n)
        for s in range(0,t-5): row[di(s)]+=1
        for s in range(t+1): row[ri(s)]-=1
        A.append(row); b.append(0.0)
    roweq=np.zeros(n)
    for s in range(T): roweq[ri(s)]+=1; roweq[di(s)]-=1
    res=linprog(np.zeros(n),A_ub=np.array(A),b_ub=np.array(b),A_eq=roweq.reshape(1,-1),b_eq=[0.0],bounds=[(0,None)]*n,method='highs')
    return res.status==0, res
lo,hi=0,3000
for _ in range(32):
    mid=(lo+hi)/2
    ok,_=feasible(mid)
    if ok: lo=mid
    else: hi=mid
print('bisect Pmax',lo,hi)
for P in [680.0,680.85,680.86,792.0,792.4009,792.4010,793.0,900.0]:
    ok,_=feasible(P); print(P,ok)
