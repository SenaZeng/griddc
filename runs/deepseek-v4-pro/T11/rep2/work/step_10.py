import numpy as np, pandas as pd
coeff=np.load('flow_coeffs.npz', allow_pickle=True)
base_f0=coeff['base_f0']; base_slope=coeff['base_slope']
types=coeff['types']; idxs=coeff['idxs']; connected=coeff['connected']
out_f0=coeff['out_f0']; out_slope=coeff['out_slope']
lim=np.load('limits_arrays.npz'); normal=lim['normal']; emergency=lim['emergency']
hs=pd.read_csv('load_profile.csv')['h'].values
P=158.4; T=168
# LP solution from last run: rerun LP or load saved? we didn't save. Let's rerun quickly same.
from scipy.optimize import linprog
qmax_net=np.load('q_intervals.npy')[:,1]
ub_q=qmax_net-P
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
d=res.x[:T]; r=res.x[T:]
q=P-d+r

# linear margins
margin_min=1e9; margin_info=None
# base
for t in range(T):
    flows=hs[t]*base_f0+q[t]*base_slope
    marg=normal-np.abs(flows)
    m=marg.min(); idx=marg.argmin()
    if m<margin_min:
        margin_min=m; margin_info=('base',t+1,idx,flows[idx],normal[idx],m)
# outage
for j in range(len(types)):
    if not connected[j]: continue
    for t in range(T):
        flows=hs[t]*out_f0[j]+q[t]*out_slope[j]
        marg=emergency-np.abs(flows)
        m=marg.min(); idx=marg.argmin()
        if m<margin_min:
            margin_min=m; margin_info=(types[j],idxs[j],t+1,idx,flows[idx],emergency[idx],m)
print('min margin', margin_min, margin_info)
print('num near zero margin <1e-6', end=' ')
count=0
for j in range(len(types)):
    if not connected[j]: continue
    for t in range(T):
        flows=hs[t]*out_f0[j]+q[t]*out_slope[j]
        marg=emergency-np.abs(flows)
        if marg.min()<1e-6: count+=1
for t in range(T):
    flows=hs[t]*base_f0+q[t]*base_slope
    marg=normal-np.abs(flows)
    if marg.min()<1e-6: count+=1
print(count)
print('sum d', d.sum())
# save solution
np.savez_compressed('lp_solution.npz', d=d, r=r, q=q)
