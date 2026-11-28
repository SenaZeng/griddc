import numpy as np, pandas as pd, collections
from collections import deque
ub=np.load('ub.npy'); T=len(ub); h=pd.read_csv('load_profile.csv').h.values
def feasible(P, verbose=False):
    need=np.maximum(0.0,P-ub)
    if need.max()>0.3*P+1e-12: return False,'hourly 0.3P'
    if need.sum()>0.001*P*T+1e-12: return False,'energy cap'
    cap=np.where(ub>P, np.minimum(0.15*P, ub-P), 0.0)
    q=deque()
    for t in range(T):
        c=cap[t]
        while c>1e-12 and q:
            s,a=q[0]; use=min(a,c); a-=use; c-=use
            if a<1e-12: q.popleft()
            else: q[0]=(s,a)
        while q and q[0][0]<=t-6:
            if q[0][1]>1e-9: return False,'deadline at %d'%t
            q.popleft()
        d=need[t]
        if d>0: q.append((t,d))
    if q and sum(a for s,a in q)>1e-9: return False,'leftover %.3f'%sum(a for s,a in q)
    return True,'ok'
lo,hi=205.2131,216.2
for _ in range(60):
    mid=(lo+hi)/2
    if feasible(mid)[0]: lo=mid
    else: hi=mid
print("max P approx", lo, hi, feasible(lo), feasible(hi))
# examine region
print(np.round(ub[1480:1510],3))
print(np.round(h[1480:1510],3))
