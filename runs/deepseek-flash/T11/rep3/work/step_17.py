import numpy as np, pandas as pd
d = np.load('sens.npz'); C,K,L,A = d['C'],d['K'],d['L'],d['A']
sol = np.load('lp_sol.npz'); dd_,rr_ = sol['d'], sol['r']
iv = np.load('intervals.npz'); lo,hi = iv['lo'],iv['hi']
lp = pd.read_csv('load_profile.csv'); h=lp.h.values
P=158.4; T=168
x = P - dd_ + rr_
lim = pd.read_csv('limits.csv')
for t in [8,9,10,17,18,41,42,57]:
    best=None
    for i in range(C.shape[0]):
        m=A[i]; c=C[i][m]*h[t]; k=K[i][m]; lm=L[i][m]
        a=np.minimum((-lm-c)/k,(lm-c)/k)
        j=np.argmin(a)
        v=a[j]
        if best is None or v<best[0]: best=(v,i,np.where(m)[0][j])
    print('hour',t,'h',h[t],'hi',round(hi[t],4),'scen',best[1],'branch',lim.branch_id[best[2]])
print(np.round(np.c_[h[[8,41,57]],hi[[8,41,57]],x[[8,41,57]]],4))
