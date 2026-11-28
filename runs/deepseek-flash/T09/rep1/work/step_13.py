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
    for s in range(0, t-D+1):
        Aub[k,di(s)]+=1.0
    for s in range(t+1):
        Aub[k,ri(s)]-=1.0
    k+=1
assert k==K, (k,K)
Aeq=lil_matrix((1,nvar))
for s in range(T):
    Aeq[0,ri(s)]=1.0; Aeq[0,di(s)]=-1.0
res=linprog(c=np.r_[-1.0,np.zeros(2*T)], A_ub=csr_matrix(Aub), b_ub=b, A_eq=csr_matrix(Aeq), b_eq=np.zeros(1),
            bounds=[(0,None)]*nvar, method='highs')
print(res.status, res.x[0])
x=res.x; P=x[0]; d=x[1:1+T]; r=x[1+T:]
C=np.cumsum(d); R=np.cumsum(r)
ok=all((R[t] <= C[t]+1e-9) and (R[t] >= (C[t-D] if t-D>=0 else 0)-1e-9) for t in range(T))
print("temporal ok",ok, R[-1]-C[-1], d.max(), r.max(), phi*P, rho*P)
flows = h[:,None]*A[None,:] + (P-d+r)[:,None]*ul[None,:]
ratio=np.abs(flows)/F
i=np.unravel_index(ratio.argmax(),ratio.shape); print(ratio.max(), lim.branch_id[i[1]], i[0], h[i[0]])
order=np.argsort(-ratio.max(axis=1))[:6]
print("hours with highest ratio", [(int(t),h[t],ratio[t].max()) for t in order])
np.save('flex_fixed.npy',x)
print("P flex =", P, "rigid =", 372.29557623638283)