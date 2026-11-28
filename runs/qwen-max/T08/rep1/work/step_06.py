import numpy as np, pandas as pd
from scipy.optimize import linprog

fA = np.load('fA.npy'); fB = np.load('fB.npy')
limits = pd.read_csv('limits.csv'); prof = pd.read_csv('load_profile.csv')
lim = limits.normal_mw.values
h = prof.h.values
T = len(h)

lb = np.zeros(T); ub = np.zeros(T)
for t in range(T):
    lo, hi = 0.0, np.inf
    a = h[t]*fA
    for j in range(len(lim)):
        if abs(fB[j]) < 1e-12:
            assert abs(a[j]) <= lim[j]+1e-9
            continue
        x1 = (lim[j]-a[j])/fB[j]
        x2 = (-lim[j]-a[j])/fB[j]
        lo = max(lo, min(x1,x2)); hi = min(hi, max(x1,x2))
    lb[t], ub[t] = lo, hi
print('lb', np.round(lb,3))
print('ub', np.round(ub,3))
rigid = ub.min()
print('rigid max P =', rigid, 'at hour', ub.argmin()+1)

# LP: vars [P, d1..dT, r1..rT]
nv = 1+2*T
c = np.zeros(nv); c[0] = -1.0
A = []; b = []
def row(): return np.zeros(nv)
for t in range(T):
    # P - d_t + r_t <= ub_t
    r = row(); r[0]=1; r[1+t]=-1; r[1+T+t]=1; A.append(r); b.append(ub[t])
    # -(P - d_t + r_t) <= -lb_t
    r = row(); r[0]=-1; r[1+t]=1; r[1+T+t]=-1; A.append(r); b.append(-lb[t])
    # d_t <= 0.3P ; r_t <= 0.15P
    r = row(); r[1+t]=1; r[0]=-0.3; A.append(r); b.append(0.0)
    r = row(); r[1+T+t]=1; r[0]=-0.15; A.append(r); b.append(0.0)
    # R(t) <= C(t)
    r = row(); r[1+T:1+T+t+1]=1; r[1:1+t+1]=-1; A.append(r); b.append(0.0)
    # C(t-4) <= R(t)
    if t+1-4 > 0:
        r = row(); r[1:1+(t+1-4)]=1; r[1+T:1+T+t+1]=-1; A.append(r); b.append(0.0)
Aeq = [row()]; Aeq[0][1:1+T]=1; Aeq[0][1+T:]= -1
beq = [0.0]
res = linprog(c, A_ub=np.array(A), b_ub=np.array(b), A_eq=np.array(Aeq), b_eq=beq,
              bounds=[(0,None)]*nv, method='highs')
print(res.status, res.message)
P = res.x[0]; d = res.x[1:1+T]; r = res.x[1+T:]
print('flexible max P =', P)
x = P - d + r
print('x', np.round(x,3))
print('d', np.round(d,3))
print('r', np.round(r,3))
# verify flows
maxratio = 0
for t in range(T):
    f = h[t]*fA + x[t]*fB
    maxratio = max(maxratio, np.max(np.abs(f)/lim))
print('max flow/limit ratio:', maxratio)
print('C(T)=',d.sum(),'R(T)=',r.sum())
import json
json.dump({'value': float(P), 'rigid_value': float(rigid)}, open('answer.json','w'))
print(open('answer.json').read())