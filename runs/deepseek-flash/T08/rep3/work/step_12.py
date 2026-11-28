import numpy as np, pandas as pd
from scipy.optimize import linprog
A=np.load('A.npy');B=np.load('B.npy');C=np.load('C.npy')
gen=pd.read_csv('generators.csv'); lim=pd.read_csv('limits.csv'); h=pd.read_csv('load_profile.csv')['h'].values
PT=gen.p_max_mw.sum(); L=net_L=2807.535; lid=lim.normal_mw.values
T=24; nb=len(lid); phi=0.3; rho=0.15; D=4
g=A/PT+C
e=np.array([h[t]*(L*A/PT+B) for t in range(T)])
n=1+2*T
def idd(t): return 1+t
def idr(t): return 1+T+t
def build(D):
    Aub=[];bub=[];Aeq=[];beq=[]
    for t in range(T):
        for i in range(nb):
            row=np.zeros(n); row[0]=g[i]; row[idd(t)]=-g[i]; row[idr(t)]=g[i]
            Aub.append(row); bub.append(lid[i]-e[t,i])
            Aub.append(-row); bub.append(lid[i]+e[t,i])
    for k in range(T):
        row=np.zeros(n); row[0]=-phi; row[idd(k)]=1; Aub.append(row); bub.append(0.0)
        row=np.zeros(n); row[0]=-rho; row[idr(k)]=1; Aub.append(row); bub.append(0.0)
        # R <= C
        row=np.zeros(n)
        for s in range(k+1): row[idr(s)]+=1; row[idd(s)]-=1
        Aub.append(row); bub.append(0.0)
        # C(k+1-D) <= R(k+1)
        row=np.zeros(n)
        for s in range(0, k+1-D): row[idd(s)]+=1   # hours 1..k+1-D
        for s in range(k+1): row[idr(s)]-=1
        Aub.append(row); bub.append(0.0)
    row=np.zeros(n)
    for s in range(T): row[idr(s)]+=1; row[idd(s)]-=1
    Aeq.append(row); beq.append(0.0)
    return np.array(Aub),np.array(bub),np.array(Aeq),np.array(beq)
Aub,bub,Aeq,beq=build(D)
c=np.zeros(n); c[0]=-1
res=linprog(c,A_ub=Aub,b_ub=bub,A_eq=Aeq,b_eq=beq,bounds=[(0,None)]*(n),method='highs')
print(res.status,res.message, "Pflex=",res.x[0])
P=res.x[0]; d=res.x[1:1+T]; r=res.x[1+T:]
print("d",np.round(d,3));print("r",np.round(r,3))
print("Pdc",np.round(P-d+r,3))
np.save('sol.npy',res.x)
