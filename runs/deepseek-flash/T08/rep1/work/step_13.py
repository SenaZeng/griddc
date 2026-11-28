import numpy as np, pandas as pd
from scipy.optimize import linprog
PTDF=np.load('ptdf.npy'); lim=pd.read_csv('limits.csv'); lp=pd.read_csv('load_profile.csv'); gens=pd.read_csv('generators.csv')
import pandapower as pp
net0=pp.from_json('network.json'); nb=24; T=24
pmax=gens.groupby('bus').p_max_mw.sum().reindex(range(nb),fill_value=0.0).values; Ptot=gens.p_max_mw.sum()
L0=net0.load.groupby('bus').p_mw.sum().reindex(range(nb),fill_value=0.0).values; Ltot=L0.sum()
e22=np.zeros(nb); e22[22]=1
a=PTDF@(-L0+pmax*Ltot/Ptot); c=PTDF@(pmax/Ptot-e22)
L=lim.normal_mw.values; h=lp.h.values
def build():
    n=1+2*T; A=[]; bu=[]
    def idd(t): return 1+t
    def idxr(t): return 1+T+t
    for t in range(T):
        for b in range(len(L)):
            row=np.zeros(n); row[0]=c[b]; row[idd(t)]=-c[b]; row[idxr(t)]=c[b]
            A.append(row); bu.append(L[b]-a[b]*h[t]); A.append(-row); bu.append(L[b]+a[b]*h[t])
    for t in range(T):
        row=np.zeros(n); row[idd(t)]=1; row[0]=-0.3; A.append(row); bu.append(0)
        row=np.zeros(n); row[idxr(t)]=1; row[0]=-0.15; A.append(row); bu.append(0)
        row=np.zeros(n); row[0]=-1; row[idd(t)]=1; row[idxr(t)]=-1; A.append(row); bu.append(0)
        row=np.zeros(n)
        for k in range(t+1): row[idxr(k)]+=1; row[idd(k)]-=1
        A.append(row); bu.append(0)
        row2=np.zeros(n)
        for k in range(0,t-3): row2[idd(k)]+=1
        for k in range(t+1): row2[idxr(k)]-=1
        A.append(row2); bu.append(0)
    row=np.zeros(n)
    for t in range(T): row[idxr(t)]-=1; row[idd(t)]+=1
    A.append(row); bu.append(0); A.append(-row); bu.append(0)
    return np.array(A),np.array(bu),n
A,bu,n=build()
obj=np.zeros(n); obj[0]=-1
best=None
for Ptest in [103.0958, 103.1, 103.5, 104.0]:
    A2=np.vstack([A]); bu2=bu.copy()
    row=np.zeros(n); row[0]=1; A2=np.vstack([A2,row]); bu2=np.append(bu2,Ptest)
    res=linprog(np.zeros(n)+ (0 if True else 0),A_ub=A2,b_ub=bu2,bounds=[(0,None)]*(1+2*T),method='highs')
    print(Ptest,res.status,res.message[:40])
res=linprog(obj,A_ub=A,b_ub=bu,bounds=[(0,None)]*(1+2*T),method='highs')
P=res.x[0]; d=res.x[1:1+T]; r=res.x[1+T:]
print('P*=',P)
slack=bu-A@res.x
acts=[(slack[i],i) for i in range(len(bu)) if slack[i]<1e-7]
print('n active',len(acts))
# identify: first 2*38*24 rows flows, then per-hour 3, then cumulative 2, then balance 2
for s,i in acts:
    print(i, round(s,9))
print('branch rows -> ', [(lim.branch_id.values[(i% (2*len(L)))//2], ((i% (2*len(L)))//2), 'upper' if ((i%(2*len(L)))%2==0) else 'lower') for s,i in acts if i < 2*len(L)*T][:10])
