import numpy as np, pandas as pd
fa=np.load('fa.npy'); fb=np.load('fb.npy')
limits=pd.read_csv('limits.csv'); lim=limits.normal_mw.values
h=pd.read_csv('load_profile.csv').h.values
upper=[]; lower=[]
rows=[]
for j in range(len(fa)):
    a,b,L=fa[j],fb[j],lim[j]
    for t,hh in enumerate(h):
        v=a*hh
        if abs(b)<1e-12:
            if abs(v)>L+1e-9: print('infeasible',j,t)
            continue
        d1=(L-v)/b; d2=(-L-v)/b
        lo,hi=min(d1,d2),max(d1,d2)
        lower.append((lo,j,t)); upper.append((hi,j,t))
u=min(upper); l=max(lower)
print('D max =',u, 'lower bound from', l)
print('binding branch:',limits.branch_id[u[1]],'hour idx',u[2],'h=',h[u[2]], 'limit',lim[u[1]])
# Also check D>=0 feasibility vs lower bound
