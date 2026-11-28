import numpy as np, json
from scipy import sparse
from scipy.optimize import linprog

d = np.load('coef.npz'); a,b,L,h = d['a'],d['b'],d['L'],d['h']
T=len(h); nb=len(L)

# ---- rigid ----
ub = np.inf; lb = 0.0
for l in range(nb):
    for t in range(T):
        ah = a[l]*h[t]
        if abs(b[l])<1e-12:
            assert abs(ah)<=L[l]+1e-9
        elif b[l]>0:
            ub=min(ub,(L[l]-ah)/b[l]); lb=max(lb,(-L[l]-ah)/b[l])
        else:
            ub=min(ub,(-L[l]-ah)/b[l]); lb=max(lb,(L[l]-ah)/b[l])
print('rigid lb,ub', lb, ub)
rigid = ub
# check
fl = a[:,None]*h[None,:] + b[:,None]*rigid
print('rigid max loading ratio', (np.abs(fl)/L[:,None]).max())

# ---- flexible LP ----
# z = [P, d(1..T), r(1..T)]
n = 1+2*T
rows=[]; cols=[]; vals=[]; rhs=[]
def addrow(entries, ubval):
    r=len(rhs)
    for c,v in entries:
        rows.append(r); cols.append(c); vals.append(v)
    rhs.append(ubval)

for l in range(nb):
    for t in range(T):
        ah=a[l]*h[t]
        # b*(P - d_t + r_t) <= L - ah
        addrow([(0,b[l]),(1+t,-b[l]),(1+T+t,b[l])], L[l]-ah)
        addrow([(0,-b[l]),(1+t,b[l]),(1+T+t,-b[l])], L[l]+ah)
for t in range(T):
    addrow([(0,-0.3),(1+t,1.0)], 0.0)
    addrow([(0,-0.15),(1+T+t,1.0)], 0.0)
for t in range(1,T+1):
    # R(t) <= C(t)
    e=[(1+s,-1.0) for s in range(t)]+[(1+T+s,1.0) for s in range(t)]
    addrow(e,0.0)
    # C(t-6) <= R(t)
    k=max(0,t-6)
    e=[(1+s,1.0) for s in range(k)]+[(1+T+s,-1.0) for s in range(t)]
    addrow(e,0.0)
A=sparse.coo_matrix((vals,(rows,cols)),shape=(len(rhs),n)).tocsr()
res=linprog(c=np.array([-1.0]+[0.0]*(n-1)), A_ub=A, b_ub=np.array(rhs),
            A_eq=sparse.coo_matrix(([1.0]*T+[-1.0]*T,([0]*T+[0]*T,list(range(1,1+T))+list(range(1+T,1+2*T)))),shape=(1,n)).tocsr(),
            b_eq=np.array([0.0]),
            bounds=[(0,None)]*n, method='highs')
print(res.status, res.message)
P=res.x[0]; dd=res.x[1:1+T]; rr=res.x[1+T:]
print('flex P =', P)
x = P - dd + rr
fl = a[:,None]*h[None,:] + b[:,None]*x[None,:]
print('max loading ratio', (np.abs(fl)/L[:,None]).max())
print('d range', dd.min(), dd.max(), 'r range', rr.min(), rr.max())
C=np.cumsum(dd); R=np.cumsum(rr)
print('R<=C ok', (R<=C+1e-7).all(), 'C(t-6)<=R ok', all((C[max(0,t-6)-1] if t>6 else 0)<=R[t-1]+1e-7 for t in range(1,T+1)))
print('end backlog', C[-1]-R[-1])
json.dump({'value': float(P), 'rigid_value': float(rigid)}, open('answer.json','w'))
print(open('answer.json').read())