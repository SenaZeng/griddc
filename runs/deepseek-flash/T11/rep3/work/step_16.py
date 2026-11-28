import numpy as np, pandas as pd
d = np.load('sens.npz'); C,K,L,A = d['C'],d['K'],d['L'],d['A']
sol = np.load('lp_sol.npz'); dd_,rr_ = sol['d'], sol['r']
iv = np.load('intervals.npz'); lo,hi = iv['lo'],iv['hi']
lp = pd.read_csv('load_profile.csv'); h=lp.h.values
P=158.4; T=168
x = P - dd_ + rr_
# which scenario/row sets hi at a few peak hours
lim = pd.read_csv('limits.csv')
for t in [8,9,10,17,18,41,42,57]:
    best=None
    for i in range(C.shape[0]):
        m=A[i]; c=C[i][m]*h[t]; k=K[i][m]; lm=L[i][m]
        val=(-lm-c)/k
        # hi from -lm side
        val2=(lm-c)/k
        v=min(val,val2)
        if best is None or v<best[0]: best=(v,i)
    print('hour',t,'h',h[t],'hi',hi[t],'binding scen idx',best[1], 'branch', lim.branch_id[best[1]] if best[1]<38 else best[1])
print('x vs hi at peak:', np.round(np.c_[h[[8,41,57]],hi[[8,41,57]],x[[8,41,57]]],4))
