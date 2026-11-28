import json, numpy as np
A=np.load('A.npy'); ul=np.load('ul.npy')
import pandas as pd
from scipy.optimize import linprog
from scipy.sparse import lil_matrix, csr_matrix
lim=pd.read_csv('limits.csv'); lp=pd.read_csv('load_profile.csv')
F=lim.normal_mw.values; h=lp.h.values
T=len(h); NB=len(F); phi=0.3; rho=0.15; D=6
# rigid
best=np.inf
for t in range(T):
    for l in range(NB):
        c=h[t]*A[l]
        ub=(F[l]-c)/ul[l] if ul[l]>0 else ((-F[l]-c)/ul[l] if ul[l]<0 else np.inf)
        best=min(best,ub)
rigid=best
# flexible LP
nvar=1+2*T; di=lambda t:1+t; ri=lambda t:1+T+t
K=2*NB*T+4*T
Aub=lil_matrix((K,nvar)); b=np.zeros(K); k=0
for t in range(T):
    for l in range(NB):
        c=h[t]*A[l]
        Aub[k,0]=ul[l]; Aub[k,di(t)]=-ul[l]; Aub[k,ri(t)]=ul[l]; b[k]=F[l]-c; k+=1
        Aub[k,0]=-ul[l]; Aub[k,di(t)]=ul[l]; Aub[k,ri(t)]=-ul[l]; b[k]=F[l]+c; k+=1
for t in range(T):
    Aub[k,0]=-phi; Aub[k,di(t)]=1.0; k+=1
for t in range(T):
    Aub[k,0]=-rho; Aub[k,ri(t)]=1.0; k+=1
for t in range(T):
    for s in range(t+1):
        Aub[k,ri(s)]+=1.0; Aub[k,di(s)]-=1.0
    k+=1
for t in range(T):
    for s in range(0,t-D+1):
        Aub[k,di(s)]+=1.0
    for s in range(t+1):
        Aub[k,ri(s)]-=1.0
    k+=1
Aeq=lil_matrix((1,nvar))
for s in range(T):
    Aeq[0,ri(s)]=1.0; Aeq[0,di(s)]=-1.0
res=linprog(c=np.r_[-1.0,np.zeros(2*T)],A_ub=csr_matrix(Aub),b_ub=b,A_eq=csr_matrix(Aeq),b_eq=np.zeros(1),
            bounds=[(0,None)]*nvar,method='highs')
flex=res.x[0]
ans={"value":round(float(flex),6),"rigid_value":round(float(rigid),6)}
json.dump(ans,open('answer.json','w'),indent=2)
print(ans, res.status)