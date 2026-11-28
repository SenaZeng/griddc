import json, numpy as np
from scipy.optimize import linprog
with open('intervals.json') as f: data=json.load(f)
hours=data['hours']; intervals=data['intervals']; T=len(hours); P=157.3; rho=0.15
lb=np.array([iv[0] if iv is not None else 0 for iv in intervals],float)
ub=np.array([iv[1] if iv is not None else np.inf for iv in intervals],float)

def feasible(phi):
    n=2*T
    d_idx=np.arange(T); r_idx=T+np.arange(T)
    c=np.zeros(n)
    bounds=[(0,phi*P)]*T + [(0,rho*P)]*T
    A=[]; b=[]
    for i in range(T):
        row=np.zeros(n); row[d_idx[i]]=1; row[r_idx[i]]=-1
        A.append(row); b.append(P-lb[i])
        row=np.zeros(n); row[d_idx[i]]=-1; row[r_idx[i]]=1
        A.append(row); b.append(ub[i]-P)
    for t in range(T):
        row=np.zeros(n); row[r_idx[:t+1]]=1; row[d_idx[:t+1]]=-1
        A.append(row); b.append(0)
    for t in range(6,T):
        row=np.zeros(n); row[r_idx[:t+1]]=-1; row[d_idx[:t-6+1]]=1
        A.append(row); b.append(0)
    Aeq=np.zeros((1,n)); Aeq[0,r_idx]=1; Aeq[0,d_idx]=-1
    beq=[0.0]
    res=linprog(c,A_ub=np.array(A),b_ub=np.array(b),A_eq=Aeq,b_eq=beq,bounds=bounds,method='highs')
    return res.success, res.fun if res.success else None

lo,hi=0.0,1.0
for _ in range(40):
    mid=(lo+hi)/2
    ok,_=feasible(mid)
    if ok: hi=mid
    else: lo=mid
print('binary phi',hi)
print('direct phi',0.05667611290773596)
print('diff',hi-0.05667611290773596)