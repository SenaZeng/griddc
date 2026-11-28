import numpy as np, pandas as pd, json
from scipy.optimize import linprog
from scipy import sparse

d = np.load('coef.npz'); A,B,G0 = d['A'],d['B'],d['G0']
scen = [None if s=='None' else (s.split("'")[1], int(s.split(',')[1].strip(' )'))) for s in d['scenarios']]
lim = pd.read_csv('limits.csv'); prof = pd.read_csv('load_profile.csv')
task = json.load(open('task.json')); P=task['P']; T=task['hours']; rho=task['rho']; D=task['D']
h = prof.h.values
normal = lim.normal_mw.values; emerg = lim.emergency_mw.values
nb = len(lim)

lo = np.zeros(T); hi = np.full(T, np.inf)
bad=[]
for k,out in enumerate(scen):
    limits = normal if out is None else emerg
    for j in range(nb):
        if out is not None and (out[0]=='line' and lim.branch_id[j]==f'line_{out[1]}' or out[0]=='trafo' and lim.branch_id[j]==f'trafo_{out[1]}'):
            continue
        c = G0[k,j] + A[k,j]*h
        b = B[k,j]; L = limits[j]
        if abs(b) < 1e-12:
            viol = np.abs(c) - L
            if viol.max() > 1e-9: bad.append((k,j,viol.max()))
            continue
        u = (L - c)/b; l = (-L - c)/b
        lower = np.minimum(l,u); upper = np.maximum(l,u)
        lo = np.maximum(lo, lower); hi = np.minimum(hi, upper)
print('infeasible fixed constraints:', bad)
print('min hi', hi.min(), 'max lo', lo.max(), 'any lo>hi:', (lo>hi+1e-9).any())
print('hours where hi<P:', np.where(hi<P)[0]+1)
print('hours where lo>P:', np.where(lo>P)[0]+1)

# LP: vars d_1..d_T, r_1..r_T, phi
n = 2*T+1
rows=[];cols=[];vals=[];ub=[]
def add(coefs, rhs):
    r=len(ub)
    for c,v in coefs: rows.append(r);cols.append(c);vals.append(v)
    ub.append(rhs)
for t in range(T):
    # P - d + r <= hi  -> -d + r <= hi-P
    add([(t,-1),(T+t,1)], hi[t]-P)
    # P - d + r >= lo  -> d - r <= P-lo
    add([(t,1),(T+t,-1)], P-lo[t])
    # d <= phi*P
    add([(t,1),(2*T,-P)], 0.0)
    # C(t-6) <= R(t): sum_{s<=t-6} d - sum_{s<=t} r <= 0
    co=[(s,1) for s in range(max(0,t+1-D))] + [(T+s,-1) for s in range(t+1)]
    add(co,0.0)
    # R(t) <= C(t)
    co=[(T+s,1) for s in range(t+1)] + [(s,-1) for s in range(t+1)]
    add(co,0.0)
Aub = sparse.coo_matrix((vals,(rows,cols)),shape=(len(ub),n)).tocsr()
Aeq = sparse.coo_matrix(([-1]*T+[1]*T,([0]*2*T,list(range(T))+list(range(T,2*T)))),shape=(1,n)).tocsr()
bounds=[(0,None)]*T+[(0,rho*P)]*T+[(0,1)]
cvec=np.zeros(n); cvec[-1]=1
res = linprog(cvec,A_ub=Aub,b_ub=np.array(ub),A_eq=Aeq,b_eq=[0],bounds=bounds,method='highs')
print(res.status, res.message)
phi = res.x[-1]
print('phi =', phi)
dv=res.x[:T]; rv=res.x[T:2*T]; x = P-dv+rv
print('x range', x.min(), x.max())
print('check intervals:', (x>=lo-1e-7).all(), (x<=hi+1e-7).all())
np.savez('sol.npz', phi=phi, d=dv, r=rv, x=x, lo=lo, hi=hi)