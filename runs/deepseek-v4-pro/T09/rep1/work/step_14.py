import numpy as np, pandas as pd
data=np.load('coeffs.npz')
alpha=np.concatenate([data['line_a'],data['trafo_a']]); beta=np.concatenate([data['line_b'],data['trafo_b']])
limits_df=pd.read_csv('limits.csv')
line_lim=limits_df[limits_df.branch_id.str.startswith('line_')].copy(); trafo_lim=limits_df[limits_df.branch_id.str.startswith('trafo_')].copy()
line_lim['idx']=line_lim.branch_id.str.split('_').str[1].astype(int); trafo_lim['idx']=trafo_lim.branch_id.str.split('_').str[1].astype(int)
line_lim=line_lim.sort_values('idx'); trafo_lim=trafo_lim.sort_values('idx')
F=np.concatenate([line_lim.normal_mw.values,trafo_lim.normal_mw.values])
h=pd.read_csv('load_profile.csv').h.values.astype(float); T=len(h)
P=372.295576236383
cand=[]
for t in range(T):
    for k in range(len(F)):
        a=alpha[k]*h[t]; b=beta[k]
        if b>0:
            hi=(F[k]-a)/b
            if abs(hi-P)<1e-6: cand.append((t,k,'b>0 hi'))
        elif b<0:
            # a+bP >= -F -> P <= (-F-a)/b
            hi=(-F[k]-a)/b
            if abs(hi-P)<1e-6: cand.append((t,k,'b<0 upper'))
print('binding rigid',cand)
for t,k,typ in cand[:10]:
    a=alpha[k]*h[t]; b=beta[k]
    print('t',t,'k',k,'h',h[t],'a',a,'b',b,'flow',a+b*P,'F',F[k], 'limit side', 'upper' if b*P>0 else '')
