import numpy as np, pandas as pd, json
from scipy.optimize import linprog
from scipy.sparse import lil_matrix, csr_matrix
A=np.load('A.npy'); ul=np.load('ul.npy')
lim=pd.read_csv('limits.csv'); lp=pd.read_csv('load_profile.csv')
F=lim.normal_mw.values; h=lp.h.values
T=len(h); NB=len(F); phi=0.3; rho=0.15; D=6
nvar=1+2*T
def di(t): return 1+t
def ri(t): return 1+T+t
rows=[];rhs=[]
# flow constraints
Aub=lil_matrix((2*NB*T + 2*T + 2*T + 1, nvar))
b=np.zeros(Aub.shape[0]); k=0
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
    # R(t)-C(t)<=0
    for s in range(t+1):
        Aub[k,ri(s)]+=1.0; Aub[k,di(s)]-=1.0
    k+=1
for t in range(T):
    # C(t-6)-R(t)<=0
    for s in range(0,t-D+1 if t-D>=0 else 0):
        pass
    lo=max(0,t-D)  # C(t-6) with t-6 -> indices 0..t-6-? careful
    # C(t-6)=sum_{s<=t-6} d(s) in 1-based hour indexing: hours 1..t-6 -> index 0..t-7
    for s in range(0, t-D):
        Aub[k,di(s)]+=1.0
    for s in range(t+1):
        Aub[k,ri(s)]-=1.0
    k+=1
Aeq=lil_matrix((1,nvar)); beq=np.zeros(1)
for s in range(T):
    Aeq[0,ri(s)]=1.0; Aeq[0,di(s)]=-1.0
res=linprog(c=np.r_[ -1.0, np.zeros(2*T)], A_ub=csr_matrix(Aub[:k]), b_ub=b[:k],
            A_eq=csr_matrix(Aeq), b_eq=beq,
            bounds=[(0,None)]*nvar, method='highs')
print(res.status,res.message)
print("P flex =",res.x[0])
d=res.x[1:1+T]; r=res.x[1+T:]
print("sum d",d.sum(),"sum r",r.sum())
np.save('flex.npy',res.x)