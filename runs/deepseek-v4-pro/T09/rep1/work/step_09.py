import numpy as np, pandas as pd
data=np.load('coeffs.npz')
line_a=data['line_a']; line_b=data['line_b']; trafo_a=data['trafo_a']; trafo_b=data['trafo_b']
alpha=np.concatenate([line_a,trafo_a]); beta=np.concatenate([line_b,trafo_b])
limits_df=pd.read_csv('limits.csv')
line_lim=limits_df[limits_df.branch_id.str.startswith('line_')].copy(); trafo_lim=limits_df[limits_df.branch_id.str.startswith('trafo_')].copy()
line_lim['idx']=line_lim.branch_id.str.split('_').str[1].astype(int); trafo_lim['idx']=trafo_lim.branch_id.str.split('_').str[1].astype(int)
line_lim=line_lim.sort_values('idx'); trafo_lim=trafo_lim.sort_values('idx')
F=np.concatenate([line_lim.normal_mw.values,trafo_lim.normal_mw.values])
h=pd.read_csv('load_profile.csv').h.values.astype(float)
T=len(h)
P=680.8495500000002
maxover=0; worst=None
for t in range(T):
    fl=alpha*h[t]+beta*P
    over=np.max(np.abs(fl)-F)
    if over>maxover:
        maxover=over; worst=(t,np.argmax(np.abs(fl)-F),over,np.max(np.abs(fl)))
print('at P rigid max over',maxover,'worst',worst)
# find binding constraints from analytic
candidates=[]
for t in range(T):
    for k in range(len(F)):
        a=alpha[k]*h[t]; b=beta[k]
        if b>0:
            hi=(F[k]-a)/b
            if abs(hi-P)<1e-6: candidates.append((t,k,'hi',a,b))
        elif b<0:
            upper=(-F[k]-a)/b
            if abs(upper-P)<1e-6: candidates.append((t,k,'upper',a,b))
print('binding', candidates[:20], len(candidates))
