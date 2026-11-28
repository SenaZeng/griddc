import pandas as pd, numpy as np
from scipy.optimize import linprog
lp=pd.read_csv('load_profile.csv'); h=lp.h.values; T=len(h)
Smin=np.load('Smin2.npy'); Smax=np.load('Smax2.npy'); Ltot=2707.5; Pmax_tot=3405.0
print('feasible interval overlap?', np.all(Smin<=Smax), 'min gap', (Smax-Smin).min())
# rigid
ub=Smax-h*Ltot; lb=Smin-h*Ltot
rigid=min(ub.min(), Pmax_tot-Ltot)
print('rigid',rigid, 'lb at that P', (lb-rigid).max())
def lp_solve(pmax_cap=5000):
    n=1+2*T
    di=lambda t:1+t; ri=lambda t:1+T+t
    A=[];b=[]
    for t in range(T):
        row=np.zeros(n); row[0]=1; row[di(t)]=-1; row[ri(t)]=1
        A.append(row.copy()); b.append(min(Smax[t],pmax_cap)-h[t]*Ltot)
        A.append(-row); b.append(-(Smin[t]-h[t]*Ltot))
        A.append(-row); b.append(0.0)
        r2=np.zeros(n); r2[di(t)]=1; r2[0]=-0.3; A.append(r2); b.append(0.0)
        r3=np.zeros(n); r3[ri(t)]=1; r3[0]=-0.15; A.append(r3); b.append(0.0)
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
    c=np.zeros(n); c[0]=-1
    res=linprog(c,A_ub=np.array(A),b_ub=np.array(b),A_eq=roweq.reshape(1,-1),b_eq=[0.0],bounds=[(0,pmax_cap)]+[(0,None)]*2*T,method='highs')
    return res
res=lp_solve(3405.0)
P=-res.fun; d=res.x[1:1+T]; r=res.x[1+T:]
print(res.status,'Pflex',P,'max d/P',(d/P).max(),'max r/P',(r/P).max())
S=h*Ltot+P-d+r
print('slack up',(Smax-S).min(),'slack low',(S-Smin).min(),'min pdc',(P-d+r).min())
np.save('opt_sol2.npy',res.x)
print('binding up hours',np.where((Smax-S)<1e-6)[0])
print('binding low hours',np.where((S-Smin)<1e-6)[0])
print('h range',h.min(),h.max(),'hours with max h',np.where(h==h.max())[0][:20])
