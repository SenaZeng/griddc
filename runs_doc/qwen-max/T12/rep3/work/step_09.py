import numpy as np, json
from scipy.optimize import linprog
from scipy.sparse import lil_matrix, csr_matrix

d = np.load('intervals.npz'); lo, hi = d['lo'], d['hi']
T=len(lo); P=157.3; Cmax=0.15*P; D=6

def solve(fixed_f=None):
    n=2*T+1; rows=[]; ub=[]
    for t in range(T):
        r=lil_matrix((1,n)); r[0,t]=1; r[0,2*T]=-P; rows.append(r); ub.append(0.)
    for t in range(T):
        r=lil_matrix((1,n)); r[0,t]=-1; r[0,T+t]=1; rows.append(r); ub.append(hi[t]-P)
    for t in range(T):
        r=lil_matrix((1,n)); r[0,t]=1; r[0,T+t]=-1; rows.append(r); ub.append(P-lo[t])
    for t in range(T):
        r=lil_matrix((1,n))
        for s in range(t+1): r[0,T+s]=1; r[0,s]=-1
        rows.append(r); ub.append(0.)
    for t in range(T):
        r=lil_matrix((1,n)); te=min(t+D,T-1)
        for s in range(t+1): r[0,s]=1
        for s in range(te+1): r[0,T+s]=-1
        rows.append(r); ub.append(0.)
    A=csr_matrix(np.vstack([r.toarray() for r in rows]))
    Aeq=lil_matrix((1,n))
    for s in range(T): Aeq[0,s]=1; Aeq[0,T+s]=-1
    c=np.zeros(n); c[-1]=1
    fb = (fixed_f, fixed_f) if fixed_f is not None else (0,1)
    bounds=[(0,None)]*T+[(0,Cmax)]*T+[fb]
    return linprog(c,A_ub=A,b_ub=np.array(ub),A_eq=csr_matrix(Aeq),b_eq=[0],bounds=bounds,method='highs')

fstar = float(np.load('schedule.npz')['f'])
r1 = solve(fstar-1e-7); r2 = solve(fstar+1e-7)
print('f*-1e-7:', r1.status, r1.message)
print('f*+1e-7:', r2.status)
# binding window insight
req = np.maximum(0, P-hi)
print('hours needing defer:', np.where(req>1e-9)[0]+1)
print('total required defer (MWh):', req.sum())
print('f*P =', fstar*P)
json.dump({'value': round(fstar,6)}, open('answer.json','w'))
print(open('answer.json').read())