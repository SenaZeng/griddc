import pandas as pd, numpy as np, json, pandapower as pp
M=np.load('M.npy'); net=pp.from_json('network.json')
g=pd.read_csv('generators.csv'); lim=pd.read_csv('limits.csv'); lpc=pd.read_csv('load_profile.csv')
nb=len(net.bus)
Gen=np.zeros(nb)
for _,r in g.iterrows(): Gen[int(r.bus)]+=r.p_max_mw
Gt=Gen.sum(); print("Gt",Gt)
load=np.zeros(nb)
for _,r in net.load.iterrows(): load[int(r.bus)]+=r.p_mw
D=load.sum(); print("D",D)
u=M@(Gen/Gt); w=M@(load/Gt)  # w: flow per unit L
col6=M[:,6]
A=u*1.0 - w*0.0 - M@load*(1/Gt)*1.0  # careful
A = M@(Gen*D/Gt - load)
B = u - col6
lims=lim.normal_mw.values
h=lpc.h.values; T=len(h)
print("h stats", h.min(), h.max(), h.mean())
np.save('A.npy',A); np.save('B.npy',B)
# base feasibility check |A*h|<=lim
ratio=np.abs(np.outer(A,h)).max(axis=1)/lims
print("base worst ratios per branch:")
idx=np.argsort(-ratio)
for i in idx[:10]:
    print(lim.branch_id[i], ratio[i])
print("B>0 count", (B>0).sum(), "B<0 count",(B<0).sum(), "B~0",(np.abs(B)<1e-9).sum())
print("B",np.round(B,4))
