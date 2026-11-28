import numpy as np, pandas as pd
d = np.load('sens.npz'); C,K,L,A = d['C'],d['K'],d['L'],d['A']
lp = pd.read_csv('load_profile.csv'); h = lp.h.values; T=len(h)
P=158.4
lo = np.zeros(T); hi = np.zeros(T); infeas=[]
info=[]
for t in range(T):
    lo_t, hi_t = -np.inf, np.inf
    rows=[]
    for i in range(C.shape[0]):
        m = A[i]
        c = C[i][m]*h[t]; k = K[i][m]; lm = L[i][m]
        # |c + k*x| <= lm
        for cc,kk,ll,idx in zip(c,k,lm,np.where(m)[0]):
            if abs(kk) < 1e-9:
                if abs(cc) > ll + 1e-9: infeas.append((t,i,idx,cc,ll))
                continue
            a = (-ll-cc)/kk; b = (ll-cc)/kk
            if a>b: a,b=b,a
            if a>lo_t: lo_t=a; info.append(('lo',t,i,idx,a))
            if b<hi_t: hi_t=b
    lo[t]=lo_t; hi[t]=hi_t
print('infeas count', len(infeas), infeas[:5])
print('lo range', lo.min(), lo.max())
print('hi range', hi.min(), hi.max())
print('P', P, 'P-0.3P', 0.7*P, 'P+0.15P', 1.15*P)
print('hours with hi < P:', (hi<P).sum(), ' lo > P:', (lo>P).sum())
print('hours with lo > 0.7P:', (lo>0.7*P).sum())
df = pd.DataFrame({'h':h,'lo':lo,'hi':hi})
print(df.head(30).to_string())
np.savez('intervals.npz', lo=lo, hi=hi)
