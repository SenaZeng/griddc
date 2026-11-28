import numpy as np, pandas as pd, json
from scipy.optimize import linprog

P=158.4; T=168; D=6; phi=0.3; rho=0.15
inter=np.load('q_intervals_t.npy'); lb=inter[0]; ub=inter[1]
def solve(eps):
    ub_use=ub-eps
    c=np.zeros(2*T); c[:T]=1
    A=[]; b=[]
    for t in range(T):
        row=np.zeros(2*T); row[t]=-1; row[T+t]=1; A.append(row); b.append(ub_use[t]-P)
    for t in range(T):
        row=np.zeros(2*T); row[t]=1; row[T+t]=-1; A.append(row); b.append(P-lb[t])
    for t in range(T):
        row=np.zeros(2*T); row[:t+1]=-1; row[T:T+t+1]=1; A.append(row); b.append(0)
    for t in range(T):
        if t+1<=D: continue
        m=t-D; row=np.zeros(2*T); row[:m+1]=1; row[T:T+t+1]=-1; A.append(row); b.append(0)
    Aeq=np.zeros((1,2*T)); Aeq[0,:T]=1; Aeq[0,T:]=-1; beq=[0]
    res=linprog(c,A_ub=np.array(A),b_ub=np.array(b),A_eq=Aeq,b_eq=beq,bounds=[(0,phi*P)]*T+[(0,rho*P)]*T,method='highs')
    return res
for eps in [1e-8,1e-7,1e-6,1e-5,1e-4]:
    res=solve(eps)
    print('eps',eps,'success',res.success,'obj',res.fun,'increase',res.fun-235.50086743965636)
    if eps in [1e-6,1e-5]:
        d=res.x[:T]; r=res.x[T:]
        np.save(f'd_eps_{eps}.npy',d); np.save(f'r_eps_{eps}.npy',r)
        with open(f'answer_eps_{eps}.json','w') as f: json.dump({'d':d.tolist(),'r':r.tolist()}, f)