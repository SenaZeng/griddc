import numpy as np, pandas as pd
A_line=np.load('A_line.npy'); A_trafo=np.load('A_trafo.npy')
B_line=np.load('B_line.npy'); B_trafo=np.load('B_trafo.npy')
lim=pd.read_csv('limits.csv')
L=lim.normal_mw.values
A=np.concatenate([A_line, A_trafo]); B=np.concatenate([B_line, B_trafo])
lp=pd.read_csv('load_profile.csv')['h'].values
T=len(lp)
P_lower=-np.inf; P_upper=np.inf
for k in range(len(L)):
    if abs(B[k])<1e-12:
        for t,h in enumerate(lp):
            if abs(A[k]*h)>L[k]+1e-9:
                print('B zero violation', k, t, A[k]*h, L[k])
        continue
    # for each t
    for t,h in enumerate(lp):
        if B[k]>0:
            lo=(-L[k]-A[k]*h)/B[k]
            hi=(L[k]-A[k]*h)/B[k]
        else:
            lo=(L[k]-A[k]*h)/B[k]
            hi=(-L[k]-A[k]*h)/B[k]
        P_lower=max(P_lower, lo)
        P_upper=min(P_upper, hi)
print('P_lower', P_lower, 'P_upper', P_upper)
print('rigid max', min(P_upper, np.inf) if P_upper!=np.inf else None)
# Also find binding constraints
candidates=[]
for k in range(len(L)):
    Bk=B[k]; Ak=A[k]
    for t,h in enumerate(lp):
        if Bk>0:
            lo=(-L[k]-Ak*h)/Bk; hi=(L[k]-Ak*h)/Bk
        else:
            lo=(L[k]-Ak*h)/Bk; hi=(-L[k]-Ak*h)/Bk
        candidates.append((lo,hi,k,t))
lo_bind=max(candidates, key=lambda x:x[0])
hi_bind=min(candidates, key=lambda x:x[1])
print('binding lower', lo_bind)
print('binding upper', hi_bind)
print('limit types')
for idx,k in enumerate(range(len(L))):
    pass
print('num branches', len(L))
