import numpy as np
from collections import deque
sol=np.load('lp_solution.npz'); alpha=float(sol['alpha']); dv=sol['d']; rv=sol['r']; pv=sol['p']
iv=np.load('intervals.npz'); lo,hi=iv['lo'],iv['hi']
P=157.3; T=len(dv); D=6

# strict FIFO simulation with LP's d and r sequences
q=deque()
ok=True
maxbacklog=0
for t in range(T):
    # defer new tasks first (they can be caught same hour, but FIFO serves oldest)
    if dv[t]>1e-9: q.append([t+D, dv[t]])
    rem=rv[t]
    while rem>1e-9 and q:
        take=min(q[0][1],rem); q[0][1]-=take; rem-=take
        if q[0][1]<=1e-9: q.popleft()
    if rem>1e-7: print('hour',t+1,'catch-up exceeds backlog!',rem); ok=False
    # deadline check at end of hour t: any task with deadline<=t remaining?
    if q and q[0][0]<=t:
        print('hour',t+1,'DEADLINE VIOLATION', q[0]); ok=False; break
    maxbacklog=max(maxbacklog,sum(a for _,a in q))
print('end backlog:', sum(a for _,a in q))
print('FIFO feasible with LP d,r:', ok)
print('p in [lo,hi]:', np.all(pv>=lo-1e-7) and np.all(pv<=hi+1e-7))
print('d_t <= alpha*P:', np.max(dv)<=alpha*P+1e-9, 'r_t <= 0.15P:', np.max(rv)<=0.15*P+1e-9)
print('alpha =', alpha)