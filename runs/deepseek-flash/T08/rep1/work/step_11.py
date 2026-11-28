import numpy as np, pandas as pd
from scipy.optimize import linprog
PTDF=np.load('ptdf.npy')
gens=pd.read_csv('generators.csv'); lim=pd.read_csv('limits.csv'); lp=pd.read_csv('load_profile.csv')
nb=24; T=24
pmax=gens.groupby('bus').p_max_mw.sum().reindex(range(nb), fill_value=0.0).values
Ptot=gens.p_max_mw.sum()
import pandapower as pp
net0=pp.from_json('network.json')
L0=net0.load.groupby('bus').p_mw.sum().reindex(range(nb),fill_value=0.0).values
Ltot=L0.sum(); bus22=22
e22=np.zeros(nb); e22[bus22]=1
a=PTDF@(-L0+pmax*Ltot/Ptot); c=PTDF@(pmax/Ptot-e22)
L=lim.normal_mw.values; h=lp.h.values
ne=len(L)
# vars: x0=P, x[1+t]=d_t, x[1+T+t]=r_t
n=1+2*T
def idxP(): return 0
def idd(t): return 1+t
def idxr(t): return 1+T+t
A=[]; bu=[]
for t in range(T):
    for b in range(ne):
        row=np.zeros(n); row[0]=c[b]; row[idd(t)]=-c[b]; row[idxr(t)]=c[b]
        # <= L - a*h
        A.append(row); bu.append(L[b]-a[b]*h[t])
        A.append(-row); bu.append(L[b]+a[b]*h[t])
# d_t <= 0.3P -> d_t -0.3P<=0
for t in range(T):
    row=np.zeros(n); row[idd(t)]=1; row[0]=-0.3; A.append(row); bu.append(0)
    row=np.zeros(n); row[idxr(t)]=1; row[0]=-0.15; A.append(row); bu.append(0)
    # D>=0: P - d + r >=0 -> -P+d-r <=0
    row=np.zeros(n); row[0]=-1; row[idd(t)]=1; row[idxr(t)]=-1; A.append(row); bu.append(0)
# cumulative
for t in range(T):
    row=np.zeros(n)
    # R(t) <= C(t): sum r_k - sum d_k <=0 for k<=t
    for k in range(t+1):
        row[idxr(k)]+=1; row[idd(k)]-=1
    A.append(row); bu.append(0)
    # C(t-4) <= R(t): sum_{k<=t-4} d_k - sum_{k<=t} r_k <=0
    row2=np.zeros(n)
    for k in range(0,t-3):
        row2[idd(k)]+=1
    for k in range(t+1):
        row2[idxr(k)]-=1
    A.append(row2); bu.append(0)
# R(T)=C(T)
row=np.zeros(n)
for t in range(T): row[idxr(t)]-=1; row[idd(t)]+=1
A.append(row); bu.append(0); A.append(-row); bu.append(0)
A=np.array(A); bu=np.array(bu)
bounds=[(0,None)]+[(0,None)]*(2*T)
obj=np.zeros(n); obj[0]=-1
res=linprog(obj,A_ub=A,b_ub=bu,bounds=bounds,method='highs')
print(res.status,res.message)
print('Pmax flex =',res.x[0])
np.save('flexx.npy',res.x)
print('d',np.round(res.x[1:1+T],3))
print('r',np.round(res.x[1+T:],3))
print('D',np.round(res.x[0]-res.x[1:1+T]+res.x[1+T:],3))
