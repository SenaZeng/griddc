import pickle, pandas as pd, numpy as np
from scipy.optimize import linprog

with open('coeffs_v2.pkl','rb') as f: coeffs=pickle.load(f)
limits=pd.read_csv('limits.csv'); profile=pd.read_csv('load_profile.csv')
branch_ids=coeffs['branch_ids']; connected=coeffs['connected']
n_limits=limits.set_index('branch_id')['normal_mw'].to_dict(); e_limits=limits.set_index('branch_id')['emergency_mw'].to_dict()
normal_cons=[]; n1_cons=[]
for b in branch_ids:
    typ,idx=b.split('_')[0],int(b.split('_')[1])
    bg=coeffs['bg_line'][idx] if typ=='line' else coeffs['bg_trafo'][idx]
    dc=coeffs['dc_line'][idx] if typ=='line' else coeffs['dc_trafo'][idx]
    normal_cons.append((b,bg,dc,n_limits[b]))
for j,conn in zip(branch_ids,connected):
    if not conn: continue
    out=coeffs['outages'][j]
    for b in branch_ids:
        if b==j: continue
        typ,idx=b.split('_')[0],int(b.split('_')[1])
        bg=out['bg_line'][idx] if typ=='line' else out['bg_trafo'][idx]
        dc=out['dc_line'][idx] if typ=='line' else out['dc_trafo'][idx]
        n1_cons.append((j,b,bg,dc,e_limits[b]))

def interval(h):
    L=-np.inf; U=np.inf
    for b,bg,dc,lim in normal_cons:
        base=bg*h
        if abs(dc)<1e-12:
            if abs(base)>lim+1e-9: return None
            continue
        lo=(-lim-base)/dc; hi=(lim-base)/dc
        if lo>hi: lo,hi=hi,lo
        L=max(L,lo); U=min(U,hi)
    for j,b,bg,dc,lim in n1_cons:
        base=bg*h
        if abs(dc)<1e-12:
            if abs(base)>lim+1e-9: return None
            continue
        lo=(-lim-base)/dc; hi=(lim-base)/dc
        if lo>hi: lo,hi=hi,lo
        L=max(L,lo); U=min(U,hi)
    if L>U+1e-9: return None
    return L,U

hours=profile['h'].values
T=len(hours)
P=157.3; rmax=0.15*P
Us=[]; Ls=[]
for h in hours:
    L,U=interval(h)
    Ls.append(L); Us.append(U)
Us=np.array(Us); Ls=np.array(Ls)

n=T
m=3*n+1 # not exactly
# variable index d: 0..n-1, r: n..2n-1, phi: 2n
d_idx=lambda t: t-1
r_idx=lambda t: n + (t-1)
phi_idx=2*n
N=2*n+1
c=np.zeros(N); c[phi_idx]=1.0
bounds=[(0,None)]*(2*n)+[(0,1.0)]
A=[]; b=[]
# d_t - P*phi <=0
for t in range(1,n+1):
    row=np.zeros(N); row[d_idx(t)]=1; row[phi_idx]=-P; A.append(row); b.append(0)
# r_t <= rmax
for t in range(1,n+1):
    row=np.zeros(N); row[r_idx(t)]=1; A.append(row); b.append(rmax)
# upper flow: -d+r <= U-P
for t in range(1,n+1):
    row=np.zeros(N); row[d_idx(t)]=-1; row[r_idx(t)]=1; A.append(row); b.append(Us[t-1]-P)
# lower flow: d-r <= P-L
for t in range(1,n+1):
    row=np.zeros(N); row[d_idx(t)]=1; row[r_idx(t)]=-1; A.append(row); b.append(P-Ls[t-1])
# no early recovery: sum_{s<=t}(r-d) <=0
for t in range(1,n+1):
    row=np.zeros(N)
    for s in range(1,t+1):
        row[d_idx(s)] = -1
        row[r_idx(s)] = 1
    A.append(row); b.append(0)
# age <=6: -R_t + C_{t-6} <=0 for t>6
for t in range(7,n+1):
    row=np.zeros(N)
    for s in range(1,t+1):
        row[r_idx(s)] = -1
    for s in range(1,t-6+1): # s<=t-6
        row[d_idx(s)] = 1
    A.append(row); b.append(0)
# equality final R_T=C_T
Aeq=np.zeros((1,N))
for s in range(1,n+1):
    Aeq[0,d_idx(s)]=-1
    Aeq[0,r_idx(s)]=1
beq=[0]
A=np.array(A); b=np.array(b)
print('A shape', A.shape, 'bounds', N)
res=linprog(c, A_ub=A, b_ub=b, A_eq=Aeq, b_eq=beq, bounds=bounds, method='highs')
print('success', res.success, 'status', res.message)
print('phi', res.x[phi_idx], 'phi*P', res.x[phi_idx]*P)
print('fun', res.fun)
d=res.x[:n]; r=res.x[n:2*n]
print('max d', d.max(), 'max r', r.max())
print('sum d', d.sum(), 'sum r', r.sum())
# Check constraints
C=np.cumsum(d); R=np.cumsum(r)
print('final backlog', C[-1]-R[-1])
print('viol no early', np.max(R-C))
# age
age_viol=0
for t in range(1,n+1):
    Ct6 = C[t-7] if t>6 else 0.0
    if R[t-1] < Ct6 - 1e-6: age_viol=max(age_viol,Ct6-R[t-1])
print('age viol', age_viol)
x=P-d+r
print('x min', x.min(), 'x max', x.max())
print('upper viol', np.max(x-Us))
print('lower viol', np.max(Ls-x))
print('phi result', res.x[phi_idx])
