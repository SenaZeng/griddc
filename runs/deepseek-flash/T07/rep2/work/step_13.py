import numpy as np, pandas as pd, pandapower as pp
a=np.load('a.npy'); b=np.load('b.npy')
lim=pd.read_csv('limits.csv'); lp=pd.read_csv('load_profile.csv'); gen=pd.read_csv('generators.csv')
L=lim.normal_mw.values; hs=lp.h.values
print('a9,b9',a[9],b[9])
# check exact value
from fractions import Fraction
Psum=gen.p_max_mw.sum(); Lt=2801.265
b9=300/Psum-1
a9=300*Lt/Psum-122.8625
print('b9',b9,'a9',a9)
# find all upper bounds
ub=[]
for j in range(len(L)):
    for h in hs:
        if abs(b[j])>1e-12:
            ub.append(((-L[j]-h*a[j])/b[j] if b[j]<0 else (L[j]-h*a[j])/b[j], lim.branch_id[j], h))
ub.sort()
print(ub[:5])
print('capacity bound', Psum-Lt*hs.max(), 'minh', hs.min(), (hs==hs.min()).sum())
