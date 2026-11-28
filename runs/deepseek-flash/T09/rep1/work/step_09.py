import numpy as np, pandas as pd, json
A=np.load('A.npy'); ul=np.load('ul.npy')
lim=pd.read_csv('limits.csv'); lp=pd.read_csv('load_profile.csv')
F=lim.normal_mw.values; h=lp.h.values
best=np.inf; arg=None
for t in range(len(h)):
    for l in range(len(F)):
        c=h[t]*A[l]
        if ul[l]>0: ub=(F[l]-c)/ul[l]
        elif ul[l]<0: ub=(-F[l]-c)/ul[l]
        else:
            if abs(c)>F[l]: ub=-1e9
            else: continue
        if ub<best: best=ub; arg=(t,l,lim.branch_id[l],h[t],A[l],ul[l])
        if best<0: print("NEG",t,l,ub,c,F[l],ul[l])
print(best,arg)