import numpy as np, pandas as pd
A=np.load('A.npy');B=np.load('B.npy');C=np.load('C.npy')
gen=pd.read_csv('generators.csv'); lim=pd.read_csv('limits.csv'); h=pd.read_csv('load_profile.csv')['h'].values
PT=gen.p_max_mw.sum(); L=2807.535; lid=lim.normal_mw.values; T=24; nb=len(lid)
g=A/PT+C
e=np.array([h[t]*(L*A/PT+B) for t in range(T)])
rows=[]
for t in range(T):
    for i in range(nb):
        if abs(g[i])>1e-12:
            b1=(lid[i]-e[t,i])/g[i]; b2=(-lid[i]-e[t,i])/g[i]
            rows.append((min(b1,b2),max(b1,b2),t+1,lim.branch_id[i]))
# rigid upper = min over constraints of upper bound, and lower = max of lower bounds
lo=max(r[0] for r in rows); hi=min(r[1] for r in rows)
print("rigid lo,hi",lo,hi)
for r in sorted(rows,key=lambda x:x[1])[:6]: print(r)
print("---- binding at lo side")
for r in sorted(rows,key=lambda x:-x[0])[:6]: print(r)
