import numpy as np, pandas as pd, json, time
from scipy.optimize import linprog
from scipy.sparse import lil_matrix, csr_matrix

T = 168
P = 157.3
hours = pd.read_csv('load_profile.csv').h.values
qmin = np.load('qmin.npy'); qmax = np.load('qmax.npy')
qmin_eff = np.maximum(qmin, 0.0)
# check feasibility of q intervals with q>=0
print('hours qmax < qmin_eff?', np.where(qmax < qmin_eff - 1e-9)[0])

n = 2*T + 1
phi = 0
d_start = 1
r_start = 1 + T
# bounds
lb = np.zeros(n); ub = np.full(n, np.inf)
ub[phi] = 1.0
ub[d_start:d_start+T] = P
ub[r_start:r_start+T] = 0.15*P
c = np.zeros(n); c[phi] = 1.0

rows = []; cols = []; vals = []; b_ub = []
def add_row(coeffs, b):
    # coeffs dict var_index -> val
    for j, val in coeffs.items():
        rows.append(len(b_ub)); cols.append(j); vals.append(val)
    b_ub.append(b)

# d_t - P phi <= 0
for t in range(T):
    add_row({d_start+t: 1.0, phi: -P}, 0.0)
# cumulative R_t <= C_t
for t in range(T):
    coeffs = {}
    for s in range(t+1):
        coeffs[r_start+s] = coeffs.get(r_start+s,0)+1.0
        coeffs[d_start+s] = coeffs.get(d_start+s,0)-1.0
    add_row(coeffs, 0.0)
# deadline C_{t-6} <= R_t, t=7..T
for t in range(6, T):  # t index 6 corresponds hour 7
    coeffs = {}
    for s in range(t-6+1):  # s=0..t-6
        coeffs[d_start+s] = coeffs.get(d_start+s,0)+1.0
    for s in range(t+1):
        coeffs[r_start+s] = coeffs.get(r_start+s,0)-1.0
    add_row(coeffs, 0.0)
# final equality C_T - R_T <= 0
coeffs = {}
for s in range(T):
    coeffs[d_start+s] = coeffs.get(d_start+s,0)+1.0
    coeffs[r_start+s] = coeffs.get(r_start+s,0)-1.0
add_row(coeffs, 0.0)
# branch q upper/lower per hour
for t in range(T):
    # upper: -d + r <= qmax - P
    add_row({d_start+t: -1.0, r_start+t: 1.0}, qmax[t] - P)
    # lower: d - r <= P - qmin_eff
    add_row({d_start+t: 1.0, r_start+t: -1.0}, P - qmin_eff[t])

A = csr_matrix((vals, (rows, cols)), shape=(len(b_ub), n))
print('A shape', A.shape, 'nnz', A.nnz)
t0=time.time()
res = linprog(c, A_ub=A, b_ub=np.array(b_ub), bounds=list(zip(lb, ub)), method='highs')
print('linprog status', res.status, res.message, 'time', time.time()-t0)
print('phi', res.x[phi] if res.x is not None else None)
print('fun', res.fun)
if res.success:
    d = res.x[d_start:d_start+T]
    r = res.x[r_start:r_start+T]
    q = P - d + r
    print('max d', d.max(), 'max r', r.max())
    print('q range', q.min(), q.max())
    print('viol qmin/qmax', np.where(q < qmin_eff - 1e-6)[0][:10], np.where(q > qmax + 1e-6)[0][:10])
    print('C,R equality diff', d.sum()-r.sum())
    # print some hours with q<P
    idx = np.where(q < P - 1e-6)[0]
    print('hours q<P count', len(idx), 'first', idx[:20])
    print('q at first 20', q[:20])
