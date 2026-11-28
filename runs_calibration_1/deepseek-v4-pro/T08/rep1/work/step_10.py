import numpy as np, pandas as pd, json
from scipy.optimize import linprog

A_line=np.load('A_line.npy'); A_trafo=np.load('A_trafo.npy')
B_line=np.load('B_line.npy'); B_trafo=np.load('B_trafo.npy')
lim=pd.read_csv('limits.csv')
L=lim.normal_mw.values
A=np.concatenate([A_line, A_trafo]); B=np.concatenate([B_line, B_trafo])
h=pd.read_csv('load_profile.csv')['h'].values
T=len(h); nB=len(L)
# variables: P (0), d0..d{T-1}, r0..r{T-1}
N=1+2*T
c=np.zeros(N); c[0]=-1
A_ub=[]; b_ub=[]
# bounds d_t <= 0.3 P -> -0.3P + d_t <=0; r_t <=0.15P -> -0.15P + r_t <=0
for t in range(T):
    row=np.zeros(N); row[0]=-0.3; row[1+t]=1; A_ub.append(row); b_ub.append(0)
    row=np.zeros(N); row[0]=-0.15; row[1+T+t]=1; A_ub.append(row); b_ub.append(0)
# deferral R_t - C_t <=0 for all t
for t in range(T):
    row=np.zeros(N)
    # sum r_s for s<=t minus d_s
    for s in range(t+1):
        row[1+T+s] += 1
        row[1+s] -= 1
    A_ub.append(row); b_ub.append(0)
# C(t-4) - R_t <=0 for t=5..T (indices t_idx=4..23): sum d s<=t-4 - sum r s<=t <=0
for t_idx in range(4,T):
    row=np.zeros(N)
    # d s from 0 to t_idx-4
    for s in range(t_idx-4+1):
        row[1+s] += 1
    # r s from 0 to t_idx
    for s in range(t_idx+1):
        row[1+T+s] -= 1
    A_ub.append(row); b_ub.append(0)
# line constraints for each k,t: two inequalities
for k in range(nB):
    Ak=A[k]; Bk=B[k]
    for t_idx in range(T):
        ht=h[t_idx]
        # Bk*P - Bk*d_t + Bk*r_t <= Lk - Ak*ht
        row=np.zeros(N)
        row[0]=Bk
        row[1+t_idx]=-Bk
        row[1+T+t_idx]=Bk
        A_ub.append(row); b_ub.append(L[k]-Ak*ht)
        # -Bk*P + Bk*d_t - Bk*r_t <= Lk + Ak*ht
        row=np.zeros(N)
        row[0]=-Bk
        row[1+t_idx]=Bk
        row[1+T+t_idx]=-Bk
        A_ub.append(row); b_ub.append(L[k]+Ak*ht)
# final equality sum d = sum r
A_eq=np.zeros((1,N))
for t in range(T):
    A_eq[0,1+t]=1
    A_eq[0,1+T+t]=-1
b_eq=[0]
bounds=[(0,None)]*N
res=linprog(c, A_ub=np.array(A_ub), b_ub=np.array(b_ub), A_eq=A_eq, b_eq=np.array(b_eq), bounds=bounds, method='highs')
print(res.success, res.message)
print('status', res.status)
print('P max', -res.fun if res.success else None)
print('x P', res.x[0] if res.success else None)
if res.success:
    d=res.x[1:1+T]; r=res.x[1+T:1+2*T]
    print('d', d)
    print('r', r)
    print('p', res.x[0]-d+r)
    print('sum d', d.sum(), 'sum r', r.sum())
    # check max line margins
    p=res.x[0]-d+r
    flows=A[:,None]*h[None,:] + B[:,None]*p[None,:]
    margin=(L[:,None]-np.abs(flows)).min()
    print('min margin', margin)
    print('binding constraints')
    idx=np.unravel_index(np.argmin(L[:,None]-np.abs(flows)), flows.shape)
    print(idx, A[idx[0]], B[idx[0]], h[idx[1]], p[idx[1]], flows[idx])
    # print top 5 min margins
    margins=L[:,None]-np.abs(flows)
    flat=np.argsort(margins, axis=None)[:10]
    for fi in flat:
        kk,tt=np.unravel_index(fi, margins.shape)
        print(kk,tt,margins[kk,tt], 'flow', flows[kk,tt], 'limit',L[kk], 'h',h[tt], 'p',p[tt])
