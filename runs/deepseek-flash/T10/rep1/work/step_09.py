import numpy as np, pandas as pd, collections
ub=np.load('ub.npy'); T=len(ub); h=pd.read_csv('load_profile.csv').h.values
def feasible(P, verbose=False):
    need=np.maximum(0.0,P-ub)
    if need.max()>0.3*P+1e-12: return False,'hourly 0.3P'
    if need.sum()>0.001*P*T+1e-12: return False,'energy cap'
    cap=np.where(ub>P, np.minimum(0.15*P, ub-P), 0.0)
    # greedy FIFO
    from collections import deque
    q=deque()  # (hour_index, amount)
    for t in range(T):
        c=cap[t]
        while c>1e-12 and q:
            s,a=q[0]
            use=min(a,c)
            a-=use; c-=use
            if a<1e-12: q.popleft()
            else: q[0]=(s,a)
        # deadline check: deferrals from s<=t-6 must be paid
        while q and q[0][0]<=t-6:
            if q[0][1]>1e-9: return False,'deadline at %d'%t
            q.popleft()
        d=need[t]
        if d>0: q.append((t,d))
    # end: all must be paid
    if q and sum(a for s,a in q)>1e-9: return False,'leftover %.3f'%sum(a for s,a in q)
    return True,'ok'
for P in [216.0,216.2,216.5,217,218,220]:
    print(P, feasible(P))
