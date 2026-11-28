import numpy as np, pandas as pd
PTDF=np.load('ptdf.npy')
gens=pd.read_csv('generators.csv'); lim=pd.read_csv('limits.csv'); lp=pd.read_csv('load_profile.csv')
nb=24
pmax=gens.groupby('bus').p_max_mw.sum().reindex(range(nb), fill_value=0.0).values
Ptot=gens.p_max_mw.sum()
L0=pd.read_csv('generators.csv') # placeholder
import pandapower as pp
net0=pp.from_json('network.json')
L0=net0.load.groupby('bus').p_mw.sum().reindex(range(nb),fill_value=0.0).values
Ltot=L0.sum()
bus22=22
e22=np.zeros(nb); e22[bus22]=1
a=PTDF@(-L0+pmax*Ltot/Ptot)
c=PTDF@(pmax/Ptot-e22)
L=lim.normal_mw.values
h=lp.h.values
print('branches',len(L))
# rigid
res=[]
for t in range(24):
    ub=np.inf; lb=-np.inf; ok=True
    for b in range(len(L)):
        if abs(c[b])<1e-12:
            if abs(a[b]*h[t])>L[b]: ok=False
            continue
        p1=(L[b]-a[b]*h[t])/c[b]; p2=(-L[b]-a[b]*h[t])/c[b]
        lo,hi=min(p1,p2),max(p1,p2)
        ub=min(ub,hi); lb=max(lb,lo)
    res.append((h[t],lb,ub,ok))
for r in res: print(r)
