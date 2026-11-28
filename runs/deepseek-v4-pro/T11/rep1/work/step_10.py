import numpy as np, pandas as pd, json
from scipy.optimize import linprog

T=168
P=158.4
inter=np.load('q_intervals.npy')
lb=inter[0]; ub=inter[1]
phi=0.3; rho=0.15
D=6

# Decision vector [d0..dT-1, r0..rT-1]
c=np.zeros(2*T)
c[:T]=1.0

A_rows=[]; b_rows=[]
# q upper: r - d <= ub - P  => [-1, +1] dot [d,r] <= ub-P
for t in range(T):
    row=np.zeros(2*T)
    row[t]=-1; row[T+t]=1
    A_rows.append(row); b_rows.append(ub[t]-P)
# q lower: d - r <= P-lb (probably redundant)
for t in range(T):
    row=np.zeros(2*T)
    row[t]=1; row[T+t]=-1
    A_rows.append(row); b_rows.append(P-lb[t])
# cumulative R<=C: sum r up to t - sum d up to t <=0
for t in range(T):
    row=np.zeros(2*T)
    row[:t+1] = -1.0
    row[T:T+t+1] = 1.0
    A_rows.append(row); b_rows.append(0.0)
# cumulative C(t-6)<=R: sum r up to t - sum d up to t-6 >=0 => -sum r + sum d_prev <=0
for t in range(T):
    if t+1 <= D: continue
    row=np.zeros(2*T)
    # d s=1..t-D
    m=t-D
    row[:m+1] = 1.0
    row[T:T+t+1] = -1.0
    A_rows.append(row); b_rows.append(0.0)
# equality sum d - sum r =0? sum d - sum r =0
Aeq=np.zeros((1,2*T)); Aeq[0,:T]=1; Aeq[0,T:]=-1
beq=[0.0]

A=np.array(A_rows); b=np.array(b_rows)
bounds=[(0,phi*P)]*T + [(0,rho*P)]*T
res=linprog(c, A_ub=A, b_ub=b, A_eq=Aeq, b_eq=beq, bounds=bounds, method='highs')
print(res.success, res.message)
print('objective', res.fun)
d=res.x[:T]; r=res.x[T:]
print('sum d', d.sum(), 'sum r', r.sum())
print('d nonzero count', np.sum(d>1e-7), 'r nonzero', np.sum(r>1e-7))
# print d/r around high hours
for t in range(T):
    if d[t]>1e-6 or r[t]>1e-6:
        print(t+1, 'h', round(inter[1][t],3) if False else '', 'd', round(d[t],6), 'r', round(r[t],6), 'q', round(P-d[t]+r[t],6), 'ub', round(ub[t],6), 'P-ub', round(P-ub[t],6))
# Save candidate
with open('candidate_plan.json','w') as f: json.dump({'d':d.tolist(),'r':r.tolist()}, f)
np.save('d_r_opt.npy', res.x)
print('saved')