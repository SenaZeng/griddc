import pandas as pd, numpy as np
from scipy.optimize import linprog
lp=pd.read_csv('load_profile.csv'); h=lp.h.values; T=len(h)
Smin=np.load('Smin.npy'); Smax=np.load('Smax.npy')
Ltot=2707.5; Pmax_tot=3405.0
n=1+2*T
def di(t): return 1+t
def ri(t): return 1+T+t
A=[];b=[]
for t in range(T):
    row=np.zeros(n); row[0]=1; row[di(t)]=-1; row[ri(t)]=1
    A.append(row.copy()); b.append(min(Smax[t],Pmax_tot)-h[t]*Ltot)
    A.append(-row); b.append(-(Smin[t]-h[t]*Ltot))
    A.append(-row); b.append(0.0)   # P-d+r>=0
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
bounds=[(0,5000)]+[(0,None)]*T+[(0,None)]*T
res=linprog(c,A_ub=np.array(A),b_ub=np.array(b),A_eq=roweq.reshape(1,-1),b_eq=[0.0],bounds=bounds,method='highs')
P=-res.fun
print(res.status,res.message,'P=',P)
d=res.x[1:1+T]; r=res.x[1+T:]
S=h*Ltot+P-d+r
print('max d/P',(d/P).max(),'max r/P',(r/P).max())
print('slack up',(np.minimum(Smax,Pmax_tot)-S).min(),'slack low',(S-Smin).min(),'min pdc',(P-d+r).min())
# check cumulative
C=np.cumsum(d); R=np.cumsum(r)
print('max R-C',(R-C).max(),'min R-C',(R-C).min())
print('max C(t-6)-R(t)', max((C[max(0,t-6)-1] if t-6>=1 else 0)-R[t] for t in range(T)))
print('R(T)-C(T)',R[-1]-C[-1])
# which hours bind upper
bindu=np.argsort(Smax-h*Ltot-P+d-r)[:10] if False else None
print('binding hours (S at Smax):',np.where((np.minimum(Smax,Pmax_tot)-S)<1e-6)[0][:20])
print('d>0 hours',np.where(d>1e-6)[0][:20],'r>0',np.where(r>1e-6)[0][:20])
print(np.round(S[:12],1)); print(np.round(Smax[:12],1))
np.save('opt_sol.npy',res.x)
