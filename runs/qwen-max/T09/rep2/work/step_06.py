import numpy as np
from scipy.optimize import linprog
from scipy.sparse import lil_matrix, vstack, csr_matrix

d = np.load('sens.npz', allow_pickle=True)
a,b,lim,h = d['a'],d['b'],d['lim'],d['h']
T=len(h); B=len(a)

lo = np.zeros(T); up = np.full(T, np.inf)
for t in range(T):
    ah = a*h[t]
    assert np.all(np.abs(ah[b==0]) <= lim[b==0]+1e-9)
    lows=[]; ups=[]
    for i in range(B):
        if b[i]>1e-12:
            lows.append((-lim[i]-ah[i])/b[i]); ups.append((lim[i]-ah[i])/b[i])
        elif b[i]<-1e-12:
            lows.append((lim[i]-ah[i])/b[i]); ups.append((-lim[i]-ah[i])/b[i])
    lo[t]=max(0.0, max(lows)); up[t]=min(ups)

print("max lo", lo.max(), "at", lo.argmax()+1, "min up", up.min(), "at", up.argmin()+1)
rigid = up.min()
print("rigid feasible:", lo.max()<=rigid, "rigid_value =", rigid)

# LP: vars P, d_1..d_T, r_1..r_T
n = 1+2*T
rows=[]; rhs=[]
def add(row, val):
    rows.append(row); rhs.append(val)
import scipy.sparse as sp
A = lil_matrix((6*T, n)); ub=np.zeros(6*T)
k=0
for t in range(T):
    # x <= up
    A[k,0]=1; A[k,1+t]=-1; A[k,1+T+t]=1; ub[k]=up[t]; k+=1
    # -x <= -lo
    A[k,0]=-1; A[k,1+t]=1; A[k,1+T+t]=-1; ub[k]=-lo[t]; k+=1
    # d - 0.3P <= 0
    A[k,0]=-0.3; A[k,1+t]=1; ub[k]=0; k+=1
    # r - 0.15P <= 0
    A[k,0]=-0.15; A[k,1+T+t]=1; ub[k]=0; k+=1
    # R(t)-C(t) <= 0
    for s in range(t+1):
        A[k,1+T+s]=1; A[k,1+s]=-1
    ub[k]=0; k+=1
    # C(t-6)-R(t) <= 0
    for s in range(max(0,t-5)):  # s index 0..t-6  (hours 1..t-6)
        A[k,1+s]=1
    for s in range(t+1):
        A[k,1+T+s]=-1
    ub[k]=0; k+=1
Aeq = csr_matrix(([ -1.0]*T+[1.0]*T, ([0]*T+[0]*T, list(range(1,1+T))+list(range(1+T,1+2*T)))), shape=(1,n))
c = np.zeros(n); c[0]=-1
res = linprog(c, A_ub=csr_matrix(A), b_ub=ub, A_eq=Aeq, b_eq=[0], bounds=[(0,None)]*n, method='highs')
print(res.status, res.message)
P = res.x[0]
print("flexible P =", P)
dd = res.x[1:1+T]; rr = res.x[1+T:]
x = P-dd+rr
print("check x bounds:", (x>=lo-1e-7).all(), (x<=up+1e-7).all())
C=np.cumsum(dd); R=np.cumsum(rr)
print("C(T),R(T):", C[-1], R[-1])
ok=all((C[t-6] if t>=6 else 0) <= R[t]+1e-7 <= C[t]+1e-7 for t in range(T))
print("window ok:", ok)
np.savez('lp_sol.npz', P=P, d=dd, r=rr, lo=lo, up=up, rigid=rigid)
# which hours/branches bind
for t in range(T):
    if abs(x[t]-up[t])<1e-6 or abs(x[t]-lo[t])<1e-6:
        pass
print("active hours:", [t+1 for t in range(T) if abs(x[t]-up[t])<1e-6 or abs(x[t]-lo[t])<1e-6])