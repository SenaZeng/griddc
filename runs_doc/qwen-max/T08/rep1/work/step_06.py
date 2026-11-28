import numpy as np
from scipy.optimize import linprog
from scipy.sparse import lil_matrix

d_ = np.load('bounds.npz'); lo, hi = d_['lo'], d_['hi']
T = 24; alpha, beta, D = 0.30, 0.15, 4
# vars: x = [P, d_1..d_24, r_1..r_24]
n = 1 + 2*T
c = np.zeros(n); c[0] = -1.0
rows = []; rhs = []
def add(row, b):
    rows.append(row); rhs.append(b)
for t in range(T):
    # p_t <= hi_t : P - d_t + r_t <= hi_t
    r = np.zeros(n); r[0]=1; r[1+t]=-1; r[1+T+t]=1; add(r, hi[t])
    # p_t >= lo_t
    r = np.zeros(n); r[0]=-1; r[1+t]=1; r[1+T+t]=-1; add(r, -lo[t])
    # d_t <= alpha P
    r = np.zeros(n); r[1+t]=1; r[0]=-alpha; add(r, 0)
    # r_t <= beta P
    r = np.zeros(n); r[1+T+t]=1; r[0]=-beta; add(r, 0)
    # cum r <= cum d up to t
    r = np.zeros(n); r[1:1+t+1]=-1; r[1+T:1+T+t+1]=1; add(r, 0)
    # cum d up to t <= cum r up to min(t+D, T-1)
    e = min(t+D, T-1)
    r = np.zeros(n); r[1:1+t+1]=1; r[1+T:1+T+e+1]=-1; add(r, 0)
# terminal balance equality
Aeq = np.zeros((1,n)); Aeq[0,1:1+T]=1; Aeq[0,1+T:]= -1
res = linprog(c, A_ub=np.array(rows), b_ub=np.array(rhs), A_eq=Aeq, b_eq=[0],
              bounds=[(0,None)]*n, method='highs')
print(res.status, res.message)
P = res.x[0]; d = res.x[1:1+T]; r = res.x[1+T:]
p = P - d + r
print('P flex =', P)
print('t   p_t      hi_t     d_t     r_t   backlog')
back = 0
for t in range(T):
    back += d[t]-r[t]
    print(f'{t+1:2d} {p[t]:8.3f} {hi[t]:8.3f} {d[t]:7.3f} {r[t]:7.3f} {back:8.3f}')
print('sum d, sum r:', d.sum(), r.sum())
np.savez('lp_sol.npz', P=P, d=d, r=r, p=p)