import numpy as np, pandas as pd
from scipy.optimize import linprog
A=np.load('A.npy');B=np.load('B.npy');C=np.load('C.npy')
gen=pd.read_csv('generators.csv'); lim=pd.read_csv('limits.csv'); h=pd.read_csv('load_profile.csv')['h'].values
PT=gen.p_max_mw.sum(); L=2807.535; lid=lim.normal_mw.values; T=24; nb=len(lid)
phi=0.3; rho=0.15; D=4
g=A/PT+C; e=np.array([h[t]*(L*A/PT+B) for t in range(T)])

def feas(P):
    # vars: d(24), r(24)
    n=2*T
    Aub=[];bub=[];Aeq=[];beq=[]
    for t in range(T):
        for i in range(nb):
            for sgn,rhs in ((1, lid[i]-e[t,i]-g[i]*P),(-1, lid[i]+e[t,i]+g[i]*P)):
                row=np.zeros(n)
                row[t]=-g[i]*sgn; row[T+t]=g[i]*sgn
                Aub.append(row); bub.append(rhs)
    for k in range(T):
        row=np.zeros(n); row[k]=1; Aub.append(row); bub.append(phi*P)
        row=np.zeros(n); row[T+k]=1; Aub.append(row); bub.append(rho*P)
        row=np.zeros(n)
        for s in range(k+1): row[T+s]+=1; row[s]-=1
        Aub.append(row); bub.append(0.0)
        row=np.zeros(n)
        for s in range(0,k+1-D): row[s]+=1
        for s in range(k+1): row[T+s]-=1
        Aub.append(row); bub.append(0.0)
    row=np.zeros(n)
    for s in range(T): row[T+s]+=1; row[s]-=1
    Aeq.append(row); beq.append(0.0)
    r=linprog(np.zeros(n),A_ub=np.array(Aub),b_ub=np.array(bub),A_eq=np.array(Aeq),b_eq=np.array(beq),bounds=[(0,None)]*n,method='highs')
    return r.status==0, r

for P in [103.0, 103.0957, 103.0958, 103.1, 104.0, 110.0]:
    ok,_=feas(P); print(P, ok)
lo,hi=0.0,4000.0
for _ in range(60):
    mid=(lo+hi)/2
    if feas(mid)[0]: lo=mid
    else: hi=mid
print("flex max (binary)", lo)
