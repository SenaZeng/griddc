import pandas as pd, numpy as np
from scipy.optimize import linprog
from scipy.sparse import lil_matrix, csr_matrix
lp=pd.read_csv('load_profile.csv'); h=lp.h.values; T=len(h)
Ltot=2707.5; Smin=1660.059249125795; Smax=3388.34955
n=1+2*T
A=[];b=[]
# index helpers
def di(t): return 1+t
def ri(t): return 1+T+t
Aeq=[];beq=[]
for t in range(T):
    row=np.zeros(n); row[0]=1; row[di(t)]=-1; row[ri(t)]=1
    # S <= Smax
    A.append(row.copy()); b.append(Smax-h[t]*Ltot)
    A.append(-row); b.append(-(Smin-h[t]*Ltot))
    A.append(-row); b.append(0.0)  # P-d+r>=0
    r2=np.zeros(n); r2[di(t)]=1; r2[0]=-0.3
    A.append(r2); b.append(0.0)
    r3=np.zeros(n); r3[ri(t)]=1; r3[0]=-0.15
    A.append(r3); b.append(0.0)
for t in range(T):
    row=np.zeros(n)
    for s in range(t+1):
        row[ri(s)]+=1; row[di(s)]-=1
    A.append(row); b.append(0.0)
for t in range(T):
    row=np.zeros(n)
    for s in range(max(0,t-6)+0,t-6+1):  # s <= t-6
        if s<=t-6: row[di(s)]+=1
    for s in range(t+1): row[ri(s)]-=1
    A.append(row); b.append(0.0)
roweq=np.zeros(n)
for s in range(T): roweq[ri(s)]+=1; roweq[di(s)]-=1
Aeq.append(roweq); beq.append(0.0)
c=np.zeros(n); c[0]=-1
bounds=[(0,5000)]+[(0,None)]*T+[(0,None)]*T
res=linprog(c,A_ub=np.array(A),b_ub=np.array(b),A_eq=np.array(Aeq),b_eq=np.array(beq),bounds=bounds,method='highs')
print(res.status,res.message,-res.fun)
P=-res.fun
d=res.x[1:1+T]; r=res.x[1+T:]
S=h*Ltot+P-d+r
print('P=',P,'min Slack', (Smax-S).min(),'min S-Smin',(S-Smin).min(),'min pdc',(P-d+r).min())
print('d max',d.max(),'r max',r.max(),'max d/P',d.max()/P,'max r/P',r.max()/P)
print('sum d',d.sum(),'sum r',r.sum())
print(np.round(S[:24],1))
