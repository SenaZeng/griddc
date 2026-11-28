import numpy as np, pandas as pd
d=np.load('/work/coeff.npz')
A=d['A']; B=d['B']; L0=float(d['L0'])
limits=pd.read_csv('limits.csv')
h=pd.read_csv('load_profile.csv')['h'].values.astype(float)
T=len(h)
L=limits['normal_mw'].values.astype(float)
print('T', T, 'L0', L0, 'branches', len(A))
Ymin=np.zeros(T); Ymax=np.zeros(T)
for t in range(T):
    ht=h[t]
    lo=-np.inf; hi=np.inf
    for k in range(len(A)):
        if abs(B[k])<1e-12:
            # y unconstrained by this branch; need check abs(A h) <= L
            if abs(A[k]*ht) > L[k] + 1e-9:
                lo=np.inf; hi=-np.inf
        else:
            v1=(L[k]-A[k]*ht)/B[k]
            v2=(-L[k]-A[k]*ht)/B[k]
            lk=min(v1,v2); hk=max(v1,v2)
            lo=max(lo,lk); hi=min(hi,hk)
    if lo < 0: lo=0.0
    Ymin[t]=lo; Ymax[t]=hi
print('Ymin max', Ymin.max(), 'Ymax min', Ymax.min())
print('rigid max (min Ymax)', Ymax.min())
print('hours with Ymax < 0?', np.where(Ymax<0)[0][:10], 'count', np.sum(Ymax<0))
print('infeasible background count (Ymin>Ymax)', np.sum(Ymin>Ymax))
print('Ymin > Ymax examples', np.where(Ymin>Ymax)[0][:10])
# find top 20 hours with smallest Ymax and their h, Ymin
idx=np.argsort(Ymax)[:20]
for i in idx:
    print(i+1, 'h', h[i], 'Ymin', Ymin[i], 'Ymax', Ymax[i], 'binding?')
# Find binding branches for min U hours
for t in [idx[0]]:
    ht=h[t]
    print('t',t+1,'h',ht)
    for k in range(len(A)):
        if abs(B[k])<1e-12: continue
        v1=(L[k]-A[k]*ht)/B[k]; v2=(-L[k]-A[k]*ht)/B[k]
        if min(v1,v2) <= Ymax[t]+1e-6 and max(v1,v2) >= Ymax[t]-1e-6:
            print('binding upper?', limits.branch_id[k], 'A',A[k],'B',B[k], 'v', v1,v2, 'limit',L[k])
        if max(v1,v2) >= Ymin[t]-1e-6 and min(v1,v2) <= Ymin[t]+1e-6:
            print('binding lower?', limits.branch_id[k], v1,v2)
np.savez('/work/intervals.npz', Ymin=Ymin, Ymax=Ymax, h=h)