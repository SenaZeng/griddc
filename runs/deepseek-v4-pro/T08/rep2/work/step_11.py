import numpy as np, pandas as pd
from scipy.optimize import linprog

coeffs = np.load('coeffs.npz')
F0_line = coeffs['F0_line']; F0_trafo = coeffs['F0_trafo']
s_line = coeffs['s_line']; s_trafo = coeffs['s_trafo']
B = float(coeffs['B']); S = float(coeffs['S'])
limits = pd.read_csv('limits.csv')
profile = pd.read_csv('load_profile.csv')
h = profile.h.values.astype(float)
L = limits.normal_mw.values.astype(float)
F0 = np.concatenate([F0_line, F0_trafo])
s = np.concatenate([s_line, s_trafo])
T = 24
n_branch = len(L)
n_vars = 1 + 2*T
# var index: 0=P, 1..24=d_t (t=1..24), 25..48=r_t
P_idx = 0
d_idx = lambda t: 1 + (t-1)
r_idx = lambda t: 1 + T + (t-1)

A_ub = []
b_ub = []
A_eq = []
b_eq = []

# d_t - 0.3 P <= 0
for t in range(1, T+1):
    row = np.zeros(n_vars); row[P_idx] = -0.3; row[d_idx(t)] = 1.0
    A_ub.append(row); b_ub.append(0.0)
# r_t - 0.15 P <= 0
for t in range(1, T+1):
    row = np.zeros(n_vars); row[P_idx] = -0.15; row[r_idx(t)] = 1.0
    A_ub.append(row); b_ub.append(0.0)
# R_t - C_t <= 0
for t in range(1, T+1):
    row = np.zeros(n_vars)
    for i in range(1, t+1):
        row[r_idx(i)] += 1.0
        row[d_idx(i)] -= 1.0
    A_ub.append(row); b_ub.append(0.0)
# C_{t-4} - R_t <= 0 ; C(t-4)=sum d up to max(0,t-4)
for t in range(1, T+1):
    row = np.zeros(n_vars)
    upto = t-4
    if upto > 0:
        for i in range(1, upto+1):
            row[d_idx(i)] += 1.0
    for i in range(1, t+1):
        row[r_idx(i)] -= 1.0
    A_ub.append(row); b_ub.append(0.0)

# flow constraints
for b in range(n_branch):
    sb = s[b]
    for t in range(1, T+1):
        ht = h[t-1]
        # +s*P - s*d + s*r <= L - ht*F0
        row = np.zeros(n_vars)
        row[P_idx] = sb
        row[d_idx(t)] = -sb
        row[r_idx(t)] = sb
        A_ub.append(row); b_ub.append(float(L[b] - ht*F0[b]))
        # -s*P + s*d - s*r <= L + ht*F0
        row = np.zeros(n_vars)
        row[P_idx] = -sb
        row[d_idx(t)] = sb
        row[r_idx(t)] = -sb
        A_ub.append(row); b_ub.append(float(L[b] + ht*F0[b]))

# equality final R_T - C_T = 0
row = np.zeros(n_vars)
for i in range(1, T+1):
    row[r_idx(i)] += 1.0
    row[d_idx(i)] -= 1.0
A_eq.append(row); b_eq.append(0.0)

# solve
res = linprog(c=[-1.0]+[0.0]*(n_vars-1), A_ub=np.array(A_ub), b_ub=np.array(b_ub),
              A_eq=np.array(A_eq), b_eq=np.array(b_eq), bounds=[(0,None)]*n_vars,
              method='highs')
print(res)
if res.success:
    P = res.x[P_idx]
    d = res.x[1:25]
    r = res.x[25:49]
    print('P flexible', P)
    print('d', np.round(d,6))
    print('r', np.round(r,6))
    print('sum d', d.sum(), 'sum r', r.sum())
    Xdc = P - d + r
    print('Xdc', np.round(Xdc,6))
    print('min/max Xdc', Xdc.min(), Xdc.max(), 'bounds 0.7P,1.15P',0.7*P,1.15*P)
    # report binding flow constraints (slack near zero)
    A = np.array(A_ub); slack = b_ub - A.dot(res.x)
    tight = np.where(slack < 1e-6)[0]
    print('num tight ineq', len(tight))
    # map tight indices after first 96
    for idx in tight:
        if idx >= 96:
            b = (idx-96)//(2*T)  # wait first 4*24=96 constraints then flow: each b has 2*T rows
            j = idx-96
            b = j//(2*T)
            k = j % (2*T)
            t = k//2 + 1
            sign = k % 2
            print('tight flow', limits.branch_id[b], 't', t, 'sign', sign, 'slack', slack[idx])
