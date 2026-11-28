import json, numpy as np
from scipy.optimize import linprog

# Load precomputed intervals from intervals.json
with open('intervals.json') as f:
    data=json.load(f)
hours=np.array(data['hours'])
intervals=data['intervals']
T=len(hours)
P=157.3
rho=0.15

lb=np.array([iv[0] if iv is not None else 0.0 for iv in intervals], dtype=float)
ub=np.array([iv[1] if iv is not None else np.inf for iv in intervals], dtype=float)
assert np.all(np.isfinite(ub))
assert np.all(lb==0.0)

n=2*T+1
d_idx=np.arange(T); r_idx=T+np.arange(T); phi_idx=2*T
c=np.zeros(n); c[phi_idx]=1.0
bounds=[(0,None)]*(2*T)+[(0,None)]
A=[]; b=[]
# d_i <= phi*P
for i in range(T):
    row=np.zeros(n); row[d_idx[i]]=1; row[phi_idx]=-P
    A.append(row); b.append(0)
# x >= lb_i: d_i - r_i <= P - lb_i
for i in range(T):
    row=np.zeros(n); row[d_idx[i]]=1; row[r_idx[i]]=-1
    A.append(row); b.append(P-lb[i])
# x <= ub_i: -d_i + r_i <= ub_i - P
for i in range(T):
    row=np.zeros(n); row[d_idx[i]]=-1; row[r_idx[i]]=1
    A.append(row); b.append(ub[i]-P)
# r_i <= rho*P
for i in range(T):
    row=np.zeros(n); row[r_idx[i]]=1
    A.append(row); b.append(rho*P)
# R_t <= C_t
for t in range(T):
    row=np.zeros(n)
    row[r_idx[:t+1]]=1
    row[d_idx[:t+1]]=-1
    A.append(row); b.append(0)
# C_{t-6} <= R_t for hour t+1>=7
for t in range(6,T):
    row=np.zeros(n)
    row[r_idx[:t+1]]=-1
    row[d_idx[:t-6+1]]=1
    A.append(row); b.append(0)
Aeq=np.zeros((1,n)); Aeq[0,r_idx]=1; Aeq[0,d_idx]=-1
beq=np.array([0.0])

res=linprog(c, A_ub=np.array(A), b_ub=np.array(b), A_eq=Aeq, b_eq=beq, bounds=bounds, method='highs')
assert res.success, res.message
phi=float(res.x[phi_idx])
d=res.x[d_idx]; r=res.x[r_idx]
x=P-d+r
# verify
tol=1e-7
assert np.all(d>=-tol) and np.all(r>=-tol)
assert np.all(d<=phi*P+tol)
assert np.all(r<=rho*P+tol)
assert np.all(x>=lb-tol) and np.all(x<=ub+tol)
C=np.cumsum(d); R=np.cumsum(r)
assert np.all(R<=C+tol)
for t in range(6,T):
    assert C[t-6] <= R[t]+tol
assert abs(R[-1]-C[-1])<1e-6
print('Optimal phi =', phi)
print('phi*P =', phi*P)
print('max d =', d.max(), 'max r =', r.max())
print('x range =', x.min(), x.max())
print('total deferred =', d.sum())

# write answer.json
with open('answer.json','w') as f:
    json.dump({'value': phi}, f)
print('wrote answer.json')
print(open('answer.json').read())