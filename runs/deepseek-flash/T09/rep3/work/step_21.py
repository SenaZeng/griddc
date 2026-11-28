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
        row=np.zeros(n); row[di(t)]=-1; row[ri(t)]=1
        A.append(row.copy()); b.append(min(Smax[t],Pmax_tot)-h[t]*Ltot-P)
        A.append(-row); b.append(-(Smin[t]-h[t]*Ltot-P))
        A.append(-row); b.append(-P)  # P-d+r>=0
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
lo,hi=0,2000
for _ in range(30):
    mid=(lo+hi)/2
    ok,_=feasible(mid)
    if ok: lo=mid
    else: hi=mid
print('bisect Pmax',lo,hi)
