import numpy as np, json
from scipy.optimize import linprog
from scipy.sparse import lil_matrix, csr_matrix

d = np.load('intervals.npz'); lo, hi = d['lo'], d['hi']
T = len(lo); P = 157.3; Cmax = 0.15*P; D = 6
# vars: d_0..d_{T-1}, c_0..c_{T-1}, f  -> n = 2T+1
n = 2*T+1
rows=[]; lhs=[]; rhs=[]
def add(row, ub):
    rows.append(row); rhs.append(ub)
A = lil_matrix((0,n))
ub_list=[]
row_list=[]
# d_t - P f <= 0
for t in range(T):
    r = lil_matrix((1,n)); r[0,t]=1; r[0,2*T]=-P
    row_list.append(r); ub_list.append(0.0)
# -d_t + c_t <= hi_t - P
for t in range(T):
    r = lil_matrix((1,n)); r[0,t]=-1; r[0,T+t]=1
    row_list.append(r); ub_list.append(hi[t]-P)
# d_t - c_t <= P - lo_t
for t in range(T):
    r = lil_matrix((1,n)); r[0,t]=1; r[0,T+t]=-1
    row_list.append(r); ub_list.append(P-lo[t])
# C(t) - D(t) <= 0
for t in range(T):
    r = lil_matrix((1,n))
    for s in range(t+1): r[0,T+s]=1; r[0,s]=-1
    row_list.append(r); ub_list.append(0.0)
# D(t) - C(min(t+D,T-1)) <= 0
for t in range(T):
    r = lil_matrix((1,n)); tend=min(t+D,T-1)
    for s in range(t+1): r[0,s]=1
    for s in range(tend+1): r[0,T+s]=-1
    row_list.append(r); ub_list.append(0.0)
Aub = csr_matrix(np.vstack([r.toarray() for r in row_list]))
bub = np.array(ub_list)
# equality D(T-1)=C(T-1)
Aeq = lil_matrix((1,n))
for s in range(T): Aeq[0,s]=1; Aeq[0,T+s]=-1
cobj = np.zeros(n); cobj[-1]=1
bounds = [(0,None)]*T + [(0,Cmax)]*T + [(0,1)]
res = linprog(cobj, A_ub=Aub, b_ub=bub, A_eq=csr_matrix(Aeq), b_eq=[0], bounds=bounds, method='highs')
print(res.status, res.message)
f = res.x[-1]; dd = res.x[:T]; cc = res.x[T:2*T]
p = P - dd + cc
print('min f =', f)
print('max defer', dd.max(), 'max catchup', cc.max())
print('total deferred', dd.sum(), 'total caught', cc.sum())
viol = np.max(p - hi); print('max p-hi', viol, 'min p', p.min())
np.savez('schedule.npz', f=f, d=dd, c=cc, p=p)
# check backlog/deadline explicitly with FIFO simulation
backlog=[]  # list of [hour_deferred, amount]
for t in range(T):
    if dd[t]>1e-9: backlog.append([t, dd[t]])
    rem = cc[t]
    while rem>1e-9 and backlog:
        take = min(rem, backlog[0][1])
        backlog[0][1]-=take; rem-=take
        if backlog[0][1]<1e-9: backlog.pop(0)
    for h,amt in backlog:
        assert t - h <= D or (t-h==D and amt<1e-9), (t,h,amt)
print('backlog at end', backlog)
print('f rounded', round(f,6))