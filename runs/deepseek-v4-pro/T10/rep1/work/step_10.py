import numpy as np, pandas as pd
d=np.load('/work/coeff.npz'); A=d['A']; B=d['B']; L0=float(d['L0'])
limits=pd.read_csv('limits.csv'); h=pd.read_csv('load_profile.csv')['h'].values.astype(float); T=len(h); L=limits['normal_mw'].values.astype(float)
Ymin=np.zeros(T); Ymax=np.zeros(T)
binding=[]
for t in range(T):
    ht=h[t]; best=np.inf; bk=-1; lo=-np.inf
    for k in range(len(A)):
        if abs(B[k])<1e-12:
            if abs(A[k]*ht)>L[k]+1e-9:
                lo=np.inf; best=-np.inf
            continue
        v1=(L[k]-A[k]*ht)/B[k]; v2=(-L[k]-A[k]*ht)/B[k]
        lk=min(v1,v2); hk=max(v1,v2)
        if hk < best:
            best=hk; bk=k
        if lk>lo: lo=lk
    Ymax[t]=best; Ymin[t]=max(0.0,lo); binding.append(bk)
idx=int(np.argmin(Ymax))
print('min U t', idx+1, 'h', h[idx], 'Ymax', Ymax[idx], 'binding branch', limits.branch_id[binding[idx]])
for t in range(T):
    if binding[t]==binding[idx] and Ymax[t]<206:
        print(t+1, 'h',h[t],'Ymax',Ymax[t])
print('binding branch counts top')
import collections
cnt=collections.Counter([limits.branch_id[b] for b in binding])
print(cnt.most_common(10))
# For each branch, compute minimum over t of upper bound (max(v1,v2)); which yields overall min
mins=[]
for k in range(len(A)):
    m=np.inf; mt=-1
    for t in range(T):
        ht=h[t]
        v1=(L[k]-A[k]*ht)/B[k]; v2=(-L[k]-A[k]*ht)/B[k]
        hk=max(v1,v2)
        if hk<m:
            m=hk; mt=t
    mins.append((m,k,limits.branch_id[k],mt+1,h[mt]))
mins.sort()
for m,k,name,mt,hv in mins[:10]:
    print('branch',name,'min upper',m,'at t',mt,'h',hv,'B',B[k],'A',A[k])
print('overall min U', Ymax.min(), 'at', np.argmin(Ymax)+1)