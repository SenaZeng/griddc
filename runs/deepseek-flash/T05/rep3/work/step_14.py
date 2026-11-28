import pandapower as pp, numpy as np, pandas as pd, networkx as nx, pickle
st=pickle.load(open('state.pkl','rb'))
data=st['data']; lim=st['lim']; topos=st['topos']
Pmax=106.807384
# recompute flows at Pmax using affine model
res=[]
for k in topos:
    fa,fb=data[k]
    for b in fa:
        a=fa[b]; c=(fb[b]-fa[b])/100.0
        f=a+c*Pmax
        L=lim[lim.branch_id==b].iloc[0].normal_mw if k is None else lim[lim.branch_id==b].iloc[0].emergency_mw
        res.append((abs(f)/L, b, k, f, L))
res.sort(reverse=True)
for r in res[:15]: print(round(r[0],5), r[1], r[2], round(r[3],3), r[4])