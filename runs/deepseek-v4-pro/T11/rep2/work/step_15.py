import numpy as np, pandas as pd
from scipy.optimize import linprog
P=158.4; T=168; EPS=1e-4
qmax_net=np.load('q_intervals.npy')[:,1]
ub_q=qmax_net-EPS-P
c=np.r_[np.ones(T), np.zeros(T)]
bounds=[(0,0.3*P)]*T+[(0,0.15*P)]*T
A_ub=[]; b_ub=[]
for t in range(T):
    row=np.zeros(2*T); row[t]=-1; row[T+t]=1; A_ub.append(row); b_ub.append(ub_q[t])
for t in range(T):
    row=np.zeros(2*T); row[:t+1]=-1; row[T:T+t+1]=1; A_ub.append(row); b_ub.append(0.0)
for hh in range(7,T+1):
    row=np.zeros(2*T); row[0:hh-6]=1; row[T:T+hh]=-1; A_ub.append(row); b_ub.append(0.0)
A_eq=np.zeros((1,2*T)); A_eq[0,:T]=1; A_eq[0,T:]=-1; b_eq=[0.0]
res=linprog(c,A_ub=np.array(A_ub),b_ub=np.array(b_ub),A_eq=A_eq,b_eq=np.array(b_eq),bounds=bounds,method='highs')
print(res.message, res.fun)
d=res.x[:T]; r=res.x[T:]
q=P-d+r
print('d range', d.min(), d.max(), 'r range', r.min(), r.max())
print('q range', q.min(), q.max(), 'qmax_net-EPS min', (qmax_net-EPS).min())
print('sum d', d.sum(), 'sum r', r.sum(), 'diff', d.sum()-r.sum())
# clamp tiny
d=np.clip(d,0,dmax:=0.3*P); r=np.clip(r,0,rmax:=0.15*P)
q=P-d+r
np.savez_compressed('final_lp_eps.npz', d=d, r=r, q=q)
# linear margin check with eps solution
coeff=np.load('flow_coeffs.npz', allow_pickle=True)
base_f0=coeff['base_f0']; base_slope=coeff['base_slope']
types=coeff['types']; idxs=coeff['idxs']; connected=coeff['connected']
out_f0=coeff['out_f0']; out_slope=coeff['out_slope']
lim=np.load('limits_arrays.npz'); normal=lim['normal']; emergency=lim['emergency']
hs=pd.read_csv('load_profile.csv')['h'].values
min_margin=np.inf; info=None
for t in range(T):
    flows=hs[t]*base_f0+q[t]*base_slope
    marg=normal-np.abs(flows); m=marg.min()
    if m<min_margin: min_margin=m; info=('base',t+1,marg.argmin(),m)
for j in range(len(types)):
    if not connected[j]: continue
    for t in range(T):
        flows=hs[t]*out_f0[j]+q[t]*out_slope[j]
        marg=emergency-np.abs(flows); m=marg.min()
        if m<min_margin: min_margin=m; info=(str(types[j]),int(idxs[j]),t+1,marg.argmin(),m)
print('linear min margin', min_margin, info)
print('d sum final', d.sum())
