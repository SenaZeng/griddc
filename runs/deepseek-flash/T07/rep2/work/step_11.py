import numpy as np, pandas as pd
a=np.load('a.npy'); b=np.load('b.npy')
lim=pd.read_csv('limits.csv'); lp=pd.read_csv('load_profile.csv'); gen=pd.read_csv('generators.csv')
L=lim.normal_mw.values; hs=lp.h.values
Psum=gen.p_max_mw.sum(); Lt=2801.265
print('max h', hs.max(), 'hours at max', (hs==hs.max()).sum(), lp[hs==hs.max()])
cap_bound = Psum - Lt*hs.max()
print('capacity bound', cap_bound)
# branch bound via LP incl. P>=0
from scipy.optimize import linprog
rows=[]; rhs=[]
for j in range(len(L)):
    for h in hs:
        rows.append([b[j]]); rhs.append(L[j]-h*a[j])
        rows.append([-b[j]]); rhs.append(L[j]+h*a[j])
res=linprog(c=[-1.0], A_ub=np.array(rows), b_ub=np.array(rhs), bounds=[(0,None)], method='highs')
print(res.x, -res.fun, res.status)
P=min(cap_bound, -res.fun)
print('Pdc max', P)
# check all constraints and unit limits at P
viol=[]
for j in range(len(L)):
    for h in hs:
        f=h*a[j]+P*b[j]
        if abs(f)>L[j]+1e-6: viol.append((lim.branch_id[j],h,f,L[j]))
print('violations', viol[:10], len(viol))
D=P+Lt*hs
print('max gen fraction', D.max()/Psum)
