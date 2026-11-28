import json, pandas as pd, numpy as np, time
from scipy.optimize import linprog
from scipy.sparse import csr_matrix

with open('flow_coeffs.json') as f: records=json.load(f)
limits=pd.read_csv('limits.csv')
profile=pd.read_csv('load_profile.csv')
P=157.3
hours=profile.h.values
branches=limits.branch_id.tolist()
normal_limits={r.branch_id:r.normal_mw for r in limits.itertuples()}
emerg_limits={r.branch_id:r.emergency_mw for r in limits.itertuples()}

def q_bounds(rec, limit_dict):
    qmin=-np.inf*np.ones(168); qmax=np.inf*np.ones(168)
    for bid,coef in rec.items():
        a=coef['alpha']; b=coef['beta']; lim=limit_dict[bid]
        if abs(a)<=1e-12:
            if np.any(np.abs(b*hours)>lim+1e-8):
                print('infeasible zero alpha', bid)
            continue
        if a>0:
            ub=(lim - b*hours)/a
            lb=(-lim - b*hours)/a
        else:
            lb=(lim - b*hours)/a
            ub=(-lim - b*hours)/a
        qmin=np.maximum(qmin,lb); qmax=np.minimum(qmax,ub)
    return qmin,qmax

qmin_g=-np.inf*np.ones(168); qmax_g=np.inf*np.ones(168)
qm,qx=q_bounds(records['normal'],normal_limits)
qmin_g=np.maximum(qmin_g,qm); qmax_g=np.minimum(qmax_g,qx)
for case,rec in records.items():
    if case=='normal' or rec is None: continue
    qm,qx=q_bounds(rec,emerg_limits)
    qmin_g=np.maximum(qmin_g,qm); qmax_g=np.minimum(qmax_g,qx)
print('normal bounds first 10')
print(qm[:10]); print(qx[:10])
print('global qmin min/max',qmin_g.min(),qmin_g.max())
print('global qmax min/max',qmax_g.min(),qmax_g.max())
print('any qmin>qmax',np.any(qmin_g>qmax_g+1e-9))
print('hours qmax<P count',np.sum(qmax_g < P-1e-9))
np.save('qmin.npy',qmin_g); np.save('qmax.npy',qmax_g)

# LP direct
T=168
qmin_eff=np.maximum(qmin_g,0)
n=2*T+1
lb=np.zeros(n); ub=np.full(n,np.inf)
ub[0]=1; ub[1:1+T]=P; ub[1+T:1+2*T]=0.15*P
c=np.zeros(n); c[0]=1
rows=[];cols=[];vals=[];b=[]
def add(dic,rhs):
    for j,v in dic.items(): rows.append(len(b)); cols.append(j); vals.append(v)
    b.append(rhs)
for t in range(T): add({1+t:1.0,0:-P},0)
for t in range(T):
    d={}
    for s in range(t+1): d[1+T+s]=d.get(1+T+s,0)+1; d[1+s]=d.get(1+s,0)-1
    add(d,0)
for t in range(6,T):
    d={}
    for s in range(t-5): d[1+s]=d.get(1+s,0)+1
    for s in range(t+1): d[1+T+s]=d.get(1+T+s,0)-1
    add(d,0)
d={}
for s in range(T): d[1+s]=d.get(1+s,0)+1; d[1+T+s]=d.get(1+T+s,0)-1
add(d,0)
for t in range(T):
    add({1+t:-1.0,1+T+t:1.0},qmax_g[t]-P)
    add({1+t:1.0,1+T+t:-1.0},P-qmin_eff[t])
A=csr_matrix((vals,(rows,cols)),shape=(len(b),n))
res=linprog(c,A_ub=A,b_ub=np.array(b),bounds=list(zip(lb,ub)),method='highs')
print('status',res.status,res.message,'phi',res.x[0])
print('fun',res.fun)
if res.success:
    d=res.x[1:1+T]; r=res.x[1+T:1+2*T]
    print('max d',d.max(),'phiP',res.x[0]*P,'max r',r.max())
    q=P-d+r
    print('q range',q.min(),q.max())
    print('viol qmin/qmax',np.sum(q<qmin_eff-1e-6),np.sum(q>qmax_g+1e-6))
    print('final diff',d.sum()-r.sum())
    print('d>0 count',np.sum(d>1e-9),'r>0 count',np.sum(r>1e-9))
