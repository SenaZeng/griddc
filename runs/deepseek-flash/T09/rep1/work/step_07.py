import numpy as np, pandas as pd
from scipy.optimize import linprog
H=np.load('H.npy'); A=np.load('A.npy'); ul=np.load('ul.npy')
lim=pd.read_csv('limits.csv'); lp=pd.read_csv('load_profile.csv')
F=lim.normal_mw.values; h=lp.h.values; T=len(h); nbranch=len(F)
# rigid
best=np.inf; arg=None
for t in range(T):
    for l in range(nbranch):
        c=h[t]*A[l]
        if abs(ul[l])<1e-12:
            if abs(c)>F[l]+1e-9: print("infeasible at",t,l)
            continue
        p1=(F[l]-c)/ul[l]; p2=(-F[l]-c)/ul[l]
        for p in (p1,p2):
            if p<best: best=p; arg=(t,l,ul[l]>0)
print("rigid",best,arg)
json.dump({'rigid':best},open('rigid.json','w'))