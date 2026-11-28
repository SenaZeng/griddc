import numpy as np, pandas as pd, json
from scipy.optimize import linprog

T=168; P=158.4; phi=0.3; rho=0.15; D=6
inter=np.load('q_intervals_t.npy'); lb=inter[0]; ub=inter[1]

c=np.zeros(2*T); c[:T]=1.0
A_rows=[]; b_rows=[]
for t in range(T):
    row=np.zeros(2*T); row[t]=-1; row[T+t]=1; A_rows.append(row); b_rows.append(ub[t]-P)
for t in range(T):
    row=np.zeros(2*T); row[t]=1; row[T+t]=-1; A_rows.append(row); b_rows.append(P-lb[t])
for t in range(T):
    row=np.zeros(2*T); row[:t+1]=-1; row[T:T+t+1]=1; A_rows.append(row); b_rows.append(0.0)
for t in range(T):
    if t+1<=D: continue
    m=t-D
    row=np.zeros(2*T); row[:m+1]=1; row[T:T+t+1]=-1; A_rows.append(row); b_rows.append(0.0)
Aeq=np.zeros((1,2*T)); Aeq[0,:T]=1; Aeq[0,T:]=-1; beq=[0.0]
A=np.array(A_rows); b=np.array(b_rows)
bounds=[(0,phi*P)]*T + [(0,rho*P)]*T
res=linprog(c,A_ub=A,b_ub=b,A_eq=Aeq,b_eq=beq,bounds=bounds,method='highs')
print(res.success,res.message,res.fun)
d=res.x[:T]; r=res.x[T:]
print('sums',d.sum(),r.sum())
# Check constraints
viol=[]
# q upper
for t in range(T):
    v = r[t]-d[t]-(ub[t]-P)
    if v>1e-9: viol.append(('q_ub',t+1,v))
# q lower
for t in range(T):
    v = d[t]-r[t]-(P-lb[t])
    if v>1e-9: viol.append(('q_lb',t+1,v))
# cumulative R<=C
C=np.cumsum(d); R=np.cumsum(r)
for t in range(T):
    v=R[t]-C[t]
    if v>1e-9: viol.append(('R-C',t+1,v))
# C(t-6)<=R
for t in range(T):
    prev=C[t-D] if t>=D else 0.0
    v=prev-R[t]
    if v>1e-9: viol.append(('Cprev-R',t+1,v))
print('viol count',len(viol)); print(viol[:10])
print('max q_ub slack positive? min', np.min(ub - (P-d+r)))
print('max d bound',np.max(d), 'max r', np.max(r))
# Save final raw
np.save('d_opt.npy',d); np.save('r_opt.npy',r)
with open('answer.json','w') as f: json.dump({'d':d.tolist(),'r':r.tolist()}, f)
print('wrote answer.json')