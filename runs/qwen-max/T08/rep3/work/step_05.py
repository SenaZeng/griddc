import numpy as np, json
from scipy.optimize import linprog
from scipy.sparse import lil_matrix, csr_matrix

m = np.load('model.npz')
lo, hi, h = m['lo'], m['hi'], m['h']
T = len(h); phi, rho, D = 0.3, 0.15, 4
n = 1 + 2*T
def iP(): return 0
def iD(t): return 1+t
def iR(t): return 1+T+t

rows=[]; rhs=[]
def add(coefs, b):
    rows.append(coefs); rhs.append(b)

for t in range(T):
    add({iP():1, iD(t):-1, iR(t):1}, hi[t])          # p_t <= hi
    add({iP():-1, iD(t):1, iR(t):-1}, -lo[t])        # p_t >= lo
    add({iD(t):1, iP():-phi}, 0.0)
    add({iR(t):1, iP():-rho}, 0.0)
    # R(t) <= C(t)
    c = {iR(s):1 for s in range(t+1)}; c.update({iD(s):-1 for s in range(t+1)})
    add(c, 0.0)
    # C(t-4) <= R(t)
    c = {iD(s):1 for s in range(max(0,t+1-D))}; c.update({iR(s):-1 for s in range(t+1)})
    add(c, 0.0)

A = lil_matrix((len(rows), n))
for i,c in enumerate(rows):
    for j,v in c.items(): A[i,j]=v
Aub = csr_matrix(A); bub = np.array(rhs)
Aeq = lil_matrix((1,n))
for s in range(T): Aeq[0,iD(s)]=1; Aeq[0,iR(s)]=-1
c = np.zeros(n); c[0] = -1
bounds = [(0,None)]*n
res = linprog(c, A_ub=Aub, b_ub=bub, A_eq=csr_matrix(Aeq), b_eq=[0], bounds=bounds, method='highs')
print(res.status, res.message)
P = res.x[0]; d = res.x[1:1+T]; r = res.x[1+T:]
p = P - d + r
print('P flex =', P)
print('d:', np.round(d,4))
print('r:', np.round(r,4))
print('p:', np.round(p,4))
print('hi:', np.round(hi,4))
C = np.cumsum(d); R = np.cumsum(r)
print('C-R:', np.round(C-R,6))
print('check C(t-4)<=R(t):', all((C[t-D] if t>=D else 0) <= R[t]+1e-7 for t in range(T)))
print('R<=C:', all(R[t] <= C[t]+1e-7 for t in range(T)))
print('end backlog:', C[-1]-R[-1])
print('p within bounds:', all(lo[t]-1e-7 <= p[t] <= hi[t]+1e-7 for t in range(T)))
json.dump({'P':P,'d':d.tolist(),'r':r.tolist(),'p':p.tolist()}, open('flex_solution.json','w'))