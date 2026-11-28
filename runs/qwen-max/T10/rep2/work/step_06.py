import numpy as np, scipy.sparse as sp
from scipy.optimize import linprog
import json

m = np.load('model.npz'); b = np.load('bounds.npz')
h = m['h']; F = m['F']; A = m['A']; B = m['B']
Xhi = b['Xhi']; Xlo = b['Xlo']; T = len(h)
phi, rho, D, eps = 0.3, 0.15, 6, 0.001

# vars: 0=P, 1..T = d_t, T+1..2T = B_t (t=1..T)
nv = 2*T+1
def iP(): return 0
def iD(t): return t          # t=1..T
def iB(t): return T+t        # t=1..T ; B_0 = 0 constant

rows=[]; cols=[]; vals=[]; ub=[]
def addrow(entries, rhs):
    r = len(ub)
    for c,v in entries:
        rows.append(r); cols.append(c); vals.append(v)
    ub.append(rhs)

for t in range(1, T+1):
    Bp = iB(t-1) if t>1 else None
    Bt = iB(t)
    # x = P + Bprev - Bt
    e = [(iP(),1.0),(Bt,-1.0)]
    if Bp is not None: e.append((Bp,1.0))
    addrow(e, Xhi[t-1])                      # x <= Xhi
    addrow([(c,-v) for c,v in e], -Xlo[t-1]) # x >= Xlo
    addrow([(iD(t),1.0),(iP(),-phi)], 0.0)   # d <= phi P
    # r = d + Bprev - Bt
    er = [(iD(t),1.0),(Bt,-1.0)]
    if Bp is not None: er.append((Bp,1.0))
    addrow(er+[(iP(),-rho)], 0.0)            # r <= rho P
    addrow([(c,-v) for c,v in er], 0.0)      # r >= 0
    # B_t <= sum_{s=t-5..t} d_s
    ew = [(Bt,1.0)] + [(iD(s),-1.0) for s in range(max(1,t-D+1), t+1)]
    addrow(ew, 0.0)
# energy
addrow([(iD(t),1.0) for t in range(1,T+1)] + [(iP(),-eps*T)], 0.0)

Aub = sp.coo_matrix((vals,(rows,cols)), shape=(len(ub), nv)).tocsr()
bub = np.array(ub)
bounds = [(0,None)] + [(0,None)]*T + [(0,None)]*(T-1) + [(0,0)]
c = np.zeros(nv); c[0] = -1.0
res = linprog(c, A_ub=Aub, b_ub=bub, bounds=bounds, method='highs')
print(res.status, res.message)
P = res.x[0]
d = res.x[1:T+1]; Bv = res.x[T+1:2*T+1]
print('flexible P =', P)
print('rigid P =', float(b['rigid']))

# reconstruct and verify
Bfull = np.concatenate([[0.0], Bv])
r = d + Bfull[:-1] - Bfull[1:]
x = P - d + r
C = np.cumsum(d); R = np.cumsum(r)
print('checks:')
print(' x range', x.min(), x.max())
print(' d max/P', d.max()/P, ' r max/P', r.max()/P)
print(' sum d / (eps P T)', d.sum()/(eps*P*T))
print(' R(T)-C(T)', R[-1]-C[-1])
print(' max R-C', (R-C).max())
Cshift = np.concatenate([np.zeros(D), C[:-D]])
print(' max C(t-6)-R(t)', (Cshift-R).max())
flow = h[:,None]*A[None,:] + x[:,None]*B[None,:]
print(' max |flow|/F', (np.abs(flow)/F[None,:]).max())
print(' x within bounds:', np.all(x<=Xhi+1e-7), np.all(x>=Xlo-1e-7))
np.savez('flex.npz', P=P, d=d, r=r, x=x)
json.dump({'value': float(P), 'rigid_value': float(b['rigid'])}, open('answer_draft.json','w'))