import numpy as np, json
from scipy.optimize import linprog
from scipy.sparse import lil_matrix, csr_matrix, vstack

d = np.load('model.npz', allow_pickle=True)
A, B, lim, h = d['A'], d['B'], d['lim'], d['h']
T = len(h); nb = len(A)

# ---- rigid analytic ----
Pmax_rigid = np.inf
for t in range(T):
    for b in range(nb):
        c = h[t]*A[b]; Bb = B[b]
        # -lim <= c + P*Bb <= lim
        if abs(Bb) < 1e-12:
            if abs(c) > lim[b] + 1e-9: Pmax_rigid = 0.0
            continue
        lo = (-lim[b]-c)/Bb; hi = (lim[b]-c)/Bb
        if lo > hi: lo, hi = hi, lo
        Pmax_rigid = min(Pmax_rigid, hi)
Pmax_rigid = max(Pmax_rigid, 0.0)
print('rigid analytic:', Pmax_rigid)

# ---- flexible LP ----
n = 1 + 2*T
def iP(): return 0
def iD(t): return 1+t
def iR(t): return 1+T+t

rows=[]; cols=[]; vals=[]; ub=[]
def add_row(entries, rhs):
    r = len(ub)
    for c,v in entries:
        rows.append(r); cols.append(c); vals.append(v)
    ub.append(rhs)

# flow constraints
for t in range(T):
    for b in range(nb):
        Bb=B[b]; c=h[t]*A[b]
        add_row([(0,Bb),(iD(t),-Bb),(iR(t),Bb)], lim[b]-c)
        add_row([(0,-Bb),(iD(t),Bb),(iR(t),-Bb)], lim[b]+c)
# d,r bounds relative to P; x>=0
for t in range(T):
    add_row([(iD(t),1.0),(0,-0.3)], 0.0)
    add_row([(iR(t),1.0),(0,-0.15)], 0.0)
    add_row([(0,-1.0),(iD(t),1.0),(iR(t),-1.0)], 0.0)
# R(t) <= C(t)
for t in range(T):
    e=[(iR(s),1.0) for s in range(t+1)]+[(iD(s),-1.0) for s in range(t+1)]
    add_row(e,0.0)
# C(t-6) <= R(t)
for t in range(6,T):
    e=[(iD(s),1.0) for s in range(t-6+1)]+[(iR(s),-1.0) for s in range(t+1)]
    add_row(e,0.0)
Aub = csr_matrix((vals,(rows,cols)), shape=(len(ub),n))
# equality R(T)=C(T)
ae=[(iR(s),1.0) for s in range(T)]+[(iD(s),-1.0) for s in range(T)]
ar=len(ub)
Aeq = csr_matrix(([v for _,v in ae],([0]*n,[c for c,_ in ae])), shape=(1,n))
cobj = np.zeros(n); cobj[0]=-1.0
res = linprog(cobj, A_ub=Aub, b_ub=np.array(ub), A_eq=Aeq, b_eq=[0.0],
              bounds=[(0,None)]*n, method='highs')
print(res.status, res.message)
P = res.x[0]; dv=res.x[1:1+T]; rv=res.x[1+T:]
x = P - dv + rv
print('flexible P:', P)
# verify
fl = h[:,None]*A[None,:] + x[:,None]*B[None,:]
print('max flow violation:', np.max(np.abs(fl)-lim[None,:]))
print('x min', x.min(), 'd max', dv.max(), 'r max', rv.max())
C=np.cumsum(dv); R=np.cumsum(rv)
print('C-R min', (C-R).min(), 'delayed check max', max(C[t-6]-R[t] for t in range(6,T)))
print('end backlog', C[-1]-R[-1])
json.dump({'value': float(P), 'rigid_value': float(Pmax_rigid)}, open('answer.json','w'))
np.savez('sol.npz', P=P, d=dv, r=rv, x=x)
print(open('answer.json').read())