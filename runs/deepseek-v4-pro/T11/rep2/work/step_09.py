import numpy as np, pandas as pd
from scipy.optimize import linprog
P = 158.4
T = 168
dmax = 0.3*P
rmax = 0.15*P
hs = pd.read_csv('load_profile.csv')['h'].values
qiv = np.load('q_intervals.npy')  # shape 168x2, qmax network
qmax_net = qiv[:,1]
print('qmax_net min', qmax_net.min(), 'max', qmax_net.max())
# effective upper constraints: P-d+r <= qmax_net -> -d+r <= qmax_net-P
ub_q = qmax_net - P
print('ub_q min max', ub_q.min(), ub_q.max())

# variables: d[0..T-1], r[0..T-1]
c = np.r_[np.ones(T), np.zeros(T)]
bounds = [(0, dmax)]*T + [(0, rmax)]*T
A_ub = []; b_ub = []
# q upper
for t in range(T):
    row = np.zeros(2*T)
    row[t] = -1.0
    row[T+t] = 1.0
    A_ub.append(row); b_ub.append(ub_q[t])
# backlog >=0: C_t - R_t >=0 -> -C_t+R_t <=0
for t in range(T):
    row = np.zeros(2*T)
    row[:t+1] = -1.0
    row[T:T+t+1] = 1.0
    A_ub.append(row); b_ub.append(0.0)
# no early: C_{t-6} - R_t <=0 for t>=7 (index t zero-based -> t+1>=7 -> t>=6)
for t in range(6, T):
    row = np.zeros(2*T)
    # C_{t-6}: indices 0..t-6 inclusive (length t-5), zero-based: first t-5? Let's use hours 1-index.
    # For hour s=t+1, constraint C_{s-6}=C_{t-5}? Wait zero t: hour t+1.
    pass
# Let's build carefully with 1-index hour hh=1..T
# constraint C_{hh-6} - R_hh <=0
# C_k = sum_{i=1}^k d_{i-1}, R_hh = sum_{j=1}^{hh} r_{j-1}
for hh in range(7, T+1):
    row = np.zeros(2*T)
    # C_{hh-6}: d indices 0..hh-7 inclusive (length hh-6)
    row[0:hh-6] = 1.0
    # -R_hh: r indices 0..hh-1 inclusive
    row[T:T+hh] = -1.0
    A_ub.append(row); b_ub.append(0.0)
# equality R_T=C_T
A_eq = np.zeros((1,2*T))
A_eq[0, :T] = 1.0
A_eq[0, T:] = -1.0
b_eq = [0.0]

res = linprog(c, A_ub=np.array(A_ub), b_ub=np.array(b_ub), A_eq=A_eq, b_eq=np.array(b_eq), bounds=bounds, method='highs')
print(res.message, res.success)
print('objective', res.fun)
d = res.x[:T]; r = res.x[T:]
print('sum d', d.sum(), 'sum r', r.sum())
print('max d', d.max(), 'max r', r.max())
# show hours with d>0 or r>0
for i,(di,ri) in enumerate(zip(d,r)):
    if di>1e-7 or ri>1e-7:
        print(i+1, 'h', hs[i], 'd', di, 'r', ri, 'q', P-di+ri, 'qmax', qmax_net[i])
