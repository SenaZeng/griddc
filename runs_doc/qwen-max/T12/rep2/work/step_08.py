import numpy as np, json
from scipy.optimize import linprog
from scipy.sparse import lil_matrix, csr_matrix

d = np.load('intervals.npz'); lo, hi, prof = d['lo'], d['hi'], d['prof']
P = 157.3; D = 6; REC = 0.15; T = len(prof)

pairs = [(t,s) for t in range(T) for s in range(t, min(t+D, T-1)+1)]
n = len(pairs); nv = n + 1  # + alpha
pidx = {p:i for i,p in enumerate(pairs)}

rows = []; rhs = []
A = lil_matrix((3*T + T, nv))
b = np.zeros(3*T + T)
r = 0
# 1) d_t <= alpha*P
for t in range(T):
    for s in range(t, min(t+D,T-1)+1): A[r, pidx[(t,s)]] = 1
    A[r, n] = -P; b[r] = 0; r += 1
# 2) r_s <= 0.15P
for s in range(T):
    for t in range(max(0,s-D), s+1): A[r, pidx[(t,s)]] = 1
    b[r] = REC*P; r += 1
# 3) p_t <= hi_t : -d_t + r_t <= hi_t - P
for t in range(T):
    for s in range(t, min(t+D,T-1)+1): A[r, pidx[(t,s)]] = -1
    for u in range(max(0,t-D), t+1): A[r, pidx[(u,t)]] = 1
    b[r] = hi[t] - P; r += 1
# 4) p_t >= lo_t : d_t - r_t <= P - lo_t
for t in range(T):
    for s in range(t, min(t+D,T-1)+1): A[r, pidx[(t,s)]] = 1
    for u in range(max(0,t-D), t+1): A[r, pidx[(u,t)]] = -1
    b[r] = P - lo[t]; r += 1

c = np.zeros(nv); c[n] = 1
bounds = [(0,None)]*n + [(0,1)]
res = linprog(c, A_ub=csr_matrix(A), b_ub=b, bounds=bounds, method='highs')
print(res.status, res.message)
alpha = res.x[n]
print('alpha =', alpha)
x = res.x[:n]
dt = np.zeros(T); rt = np.zeros(T)
for (t,s),v in zip(pairs,x):
    dt[t]+=v; rt[s]+=v
p = P - dt + rt
print('max d/P:', dt.max()/P, 'max r/P:', rt.max()/P)
print('p within intervals:', np.all(p >= lo-1e-6), np.all(p <= hi+1e-6))
np.savez('lp_solution.npz', alpha=alpha, dt=dt, rt=rt, p=p, x=x)
json.dump({'pairs':pairs}, open('lp_pairs.json','w'))
# where binding
act = np.where(dt > 1e-6)[0]
print('deferral hours:', act+1)
print('d at those:', np.round(dt[act],3))
print('recovery hours:', np.where(rt>1e-6)[0]+1)