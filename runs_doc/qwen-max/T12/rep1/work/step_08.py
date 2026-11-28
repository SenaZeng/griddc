import numpy as np, pandas as pd
d=np.load('intervals.npz'); lo,hi=d['lo'],d['hi']
P=157.3; T=len(hi); D=6; beta=0.15

def feasible(alpha, return_sched=False):
    # FIFO queue of (deadline, amount)
    from collections import deque
    q=deque()
    sched=[]
    for t in range(T):
        B=sum(a for _,a in q)
        room = hi[t]-P
        if room>=0:
            r=min(beta*P, B, room); dd=0.0
        else:
            need=-room
            if need>alpha*P+1e-9: return False
            r=min(beta*P, B, alpha*P-need)
            dd=need+r
        # catch up FIFO
        rem=r
        while rem>1e-12 and q:
            dl,a=q[0]
            take=min(a,rem); a-=take; rem-=take
            if a<=1e-12: q.popleft()
            else: q[0]=(dl,a)
        if dd>1e-12: q.append((t+D,dd))
        # check deadlines: tasks with deadline == t must be done by end of t
        if q and q[0][0]<=t: return False
        sched.append((dd,r,P-dd+r))
    if sum(a for _,a in q)>1e-9: return False
    return (True, sched) if return_sched else True

alpha_lp = float(np.load('lp_solution.npz')['alpha'])
print('greedy at LP alpha:', feasible(alpha_lp))
print('greedy at alpha-1e-6:', feasible(alpha_lp-1e-6))
# bisect
a,b=0.0,1.0
for _ in range(60):
    m=(a+b)/2
    if feasible(m): b=m
    else: a=m
print('bisected alpha:', b, 'diff vs LP:', b-alpha_lp)
ok,sched = feasible(b, True)
sch=np.array(sched)
print('max p', sch[:,2].max(), 'min p', sch[:,2].min())
print('violation of hi:', np.max(sch[:,2]-hi))
np.save('greedy_sched.npy', sch)