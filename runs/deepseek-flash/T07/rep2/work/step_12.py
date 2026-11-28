import numpy as np, pandas as pd
a=np.load('a.npy'); b=np.load('b.npy')
lim=pd.read_csv('limits.csv'); lp=pd.read_csv('load_profile.csv')
L=lim.normal_mw.values; hs=lp.h.values
P=232.4398792270531
recs=[]
for j in range(len(L)):
    for h in hs:
        f=h*a[j]+P*b[j]
        recs.append((abs(f)/L[j], lim.branch_id[j], h, f, L[j]))
recs.sort(reverse=True)
for r in recs[:6]: print(r)
# upper bounds per constraint
ub=[]
for j in range(len(L)):
    for h in hs:
        if b[j]>1e-12: ub.append(((L[j]-h*a[j])/b[j],lim.branch_id[j],h,'hi'))
        elif b[j]<-1e-12: ub.append(((-L[j]-h*a[j])/b[j],lim.branch_id[j],h,'hi'))
print(min(ub))
