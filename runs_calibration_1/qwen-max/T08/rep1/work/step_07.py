import numpy as np, pandas as pd, json
from scipy.optimize import linprog
from scipy.sparse import lil_matrix, csr_matrix

Fu=np.load('Fu.npy'); Fv=np.load('Fv.npy')
limits=pd.read_csv('limits.csv'); prof=pd.read_csv('load_profile.csv')
task=json.load(open('task.json'))
T=task['hours']; phi=task['phi']; rho=task['rho']; D=task['D']
lim=limits.normal_mw.values; h=prof.h.values
Lbase=2807.535; Gtot=3405.0
nb=len(lim)

# ---- rigid ----
up=np.inf
for t in range(T):
    for k in range(nb):
        a=Fv[k]; b=h[t]*Fu[k]; L=lim[k]
        # |a*P+b|<=L
        if abs(a)<1e-12:
            if abs(b)>L+1e-9: up=-np.inf
        else:
            p1=(L-b)/a; p2=(-L-b)/a
            up=min(up,max(p1,p2))
    up=min(up, Gtot-h[t]*Lbase)
print('rigid P max =', up)

# ---- flexible LP ----
# x = [P, d(1..T), r(1..T)]
n=1+2*T
iP=0; iD=lambda t:1+t; iR=lambda t:1+T+t
rows=[]; rhs=[]
A=lil_matrix((2*nb*T + 2*T + T + (T-D) + 1 + T + T, n))
bvec=[]
r=0
for t in range(T):
    for k in range(nb):
        a=Fv[k]; base=h[t]*Fu[k]
        A[r,iP]=a; A[r,iD(t)]=-a; A[r,iR(t)]=a; bvec.append(lim[k]-base); r+=1
        A[r,iP]=-a; A[r,iD(t)]=a; A[r,iR(t)]=-a; bvec.append(lim[k]+base); r+=1
for t in range(T):
    A[r,iP]=-phi; A[r,iD(t)]=1; bvec.append(0); r+=1
    A[r,iP]=-rho; A[r,iR(t)]=1; bvec.append(0); r+=1
for t in range(T):  # R(t)<=C(t)
    for s in range(t+1):
        A[r,iR(s)]=1; A[r,iD(s)]=-1
    bvec.append(0); r+=1
for t in range(D,T):  # C(t-D)<=R(t)
    for s in range(t-D+1):
        A[r,iD(s)]=1
    for s in range(t+1):
        A[r,iR(s)]=-1
    bvec.append(0); r+=1
# gen capacity
for t in range(T):
    A[r,iP]=1; A[r,iD(t)]=-1; A[r,iR(t)]=1; bvec.append(Gtot-h[t]*Lbase); r+=1
# Pdc>=0
for t in range(T):
    A[r,iP]=-1; A[r,iD(t)]=1; A[r,iR(t)]=-1; bvec.append(0); r+=1
Aub=csr_matrix(A[:r]); bub=np.array(bvec[:r])
# equality R(T)=C(T)
Aeq=lil_matrix((1,n))
for s in range(T):
    Aeq[0,iR(s)]=1; Aeq[0,iD(s)]=-1
c=np.zeros(n); c[0]=-1
res=linprog(c,A_ub=Aub,b_ub=bub,A_eq=csr_matrix(Aeq),b_eq=[0],bounds=[(0,None)]*n,method='highs')
print(res.status,res.message)
P=res.x[0]; d=res.x[1:1+T]; rr=res.x[1+T:]
print('flex P max =',P)
print('d',np.round(d,4)); print('r',np.round(rr,4))
Pdc=P-d+rr
print('Pdc',np.round(Pdc,4))
json.dump({'P_flex':P,'P_rigid':up,'d':d.tolist(),'r':rr.tolist()},open('lp_solution.json','w'))