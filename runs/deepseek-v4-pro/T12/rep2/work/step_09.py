import numpy as np, json
from scipy.optimize import linprog

with open('intervals.json') as f: data=json.load(f)
hours=np.array(data['hours']); intervals=data['intervals']
T=len(hours); P=157.3; rho=0.15
lb=np.array([iv[0] if iv is not None else 0.0 for iv in intervals], dtype=float)
ub=np.array([iv[1] if iv is not None else np.inf for iv in intervals], dtype=float)
print('lb max',lb.max(),'ub finite',np.isfinite(ub).all())
print('ub min',ub.min())

# Variable count
n=2*T+1
d_idx=np.arange(T); r_idx=T+np.arange(T); phi_idx=2*T
c=np.zeros(n); c[phi_idx]=1.0
bounds=[(0,None)]*(2*T)+[(0,None)]
A=[]; b=[]
# d_i - phi*P <=0
for i in range(T):
    row=np.zeros(n); row[d_idx[i]]=1; row[phi_idx]=-P
    A.append(row); b.append(0)
# x>=lb: d_i - r_i <= P-lb_i
for i in range(T):
    row=np.zeros(n); row[d_idx[i]]=1; row[r_idx[i]]=-1
    A.append(row); b.append(P-lb[i])
# x<=ub: -d_i + r_i <= ub_i - P
for i in range(T):
    row=np.zeros(n); row[d_idx[i]]=-1; row[r_idx[i]]=1
    A.append(row); b.append(ub[i]-P)
# r_i <= rho*P
for i in range(T):
    row=np.zeros(n); row[r_idx[i]]=1
    A.append(row); b.append(rho*P)
# R_t <= C_t -> sum r_s - d_s <=0 for s<=t
for t in range(T):
    row=np.zeros(n)
    row[r_idx[:t+1]]=1
    row[d_idx[:t+1]]=-1
    A.append(row); b.append(0)
# C_{t-6} <= R_t for t>=7 -> -sum_{s<=t} r_s + sum_{s<=t-6} d_s <=0
for t in range(6,T): # 0-index t corresponds hour t+1; if t+1>=7 => t>=6
    row=np.zeros(n)
    row[r_idx[:t+1]]=-1
    row[d_idx[:t-6+1]]=1
    A.append(row); b.append(0)
# equality R_T=C_T
Aeq=np.zeros((1,n)); Aeq[0,r_idx]=1; Aeq[0,d_idx]=-1
beq=np.array([0.0])

A=np.array(A); b=np.array(b)
res=linprog(c, A_ub=A, b_ub=b, A_eq=Aeq, b_eq=beq, bounds=bounds, method='highs')
print(res.success, res.message)
print('phi', res.x[phi_idx] if res.success else None)
if res.success:
    d=res.x[d_idx]; r=res.x[r_idx]
    print('sum d', d.sum(), 'sum r', r.sum(), 'max d', d.max(), 'max r', r.max())
    x=P-d+r
    print('x range', x.min(), x.max())
    print('viol x<=ub', np.max(x-ub))
    print('viol x>=lb', np.max(lb-x))
    # cumulative check
    C=np.cumsum(d); R=np.cumsum(r)
    print('R<=C viol', np.max(R-C))
    print('C6<=R viol max', max([0]+[C[t-6]-R[t] for t in range(6,T)]))
    print('final diff', R[-1]-C[-1])
    # nonzero d/r count
    print('nonzero d', np.sum(d>1e-9), 'nonzero r', np.sum(r>1e-9))
    # print first 20
    for t in range(20):
        print(t+1, 'h', hours[t], 'ub', ub[t], 'd', d[t], 'r', r[t], 'x', x[t])