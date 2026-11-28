import pandas as pd, numpy as np, json
from scipy.optimize import linprog
lp=pd.read_csv('load_profile.csv'); h=lp.h.values; T=len(h)
Smin=np.load('Smin2.npy'); Smax=np.load('Smax2.npy'); Ltot=2707.5; cap=3405.0
def feasible(P):
    n=2*T; di=lambda t:t; ri=lambda t:T+t
    A=[];b=[]
    for t in range(T):
        row=np.zeros(n); row[di(t)]=-1; row[ri(t)]=1
        A.append(row.copy()); b.append(min(Smax[t],cap)-h[t]*Ltot-P)
        row2=np.zeros(n); row2[di(t)]=1; row2[ri(t)]=-1
        A.append(row2); b.append(h[t]*Ltot+P-Smin[t])
        A.append(row2.copy()); b.append(P)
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
    r=linprog(np.zeros(n),A_ub=np.array(A),b_ub=np.array(b),A_eq=roweq.reshape(1,-1),b_eq=[0.0],bounds=[(0,None)]*n,method='highs')
    return r.status==0
lo,hi=0,3405
for _ in range(40):
    mid=(lo+hi)/2
    if feasible(mid): lo=mid
    else: hi=mid
rigid=float(np.min(Smax-h*Ltot))
print('bisect',lo,hi,'rigid',rigid)
ans={"value": round(lo,6), "rigid_value": round(rigid,6)}
json.dump(ans,open('answer.json','w'))
print(ans, open('answer.json').read())
