import numpy as np, pandas as pd, pandapower as pp, pandapower.create as pc
A=np.load('A.npy'); x=np.load('lpx.npy')
net = pp.from_json('network.json')
lim=pd.read_csv('limits.csv'); gen=pd.read_csv('generators.csv'); lp=pd.read_csv('load_profile.csv')
nb=len(net.bus); T=len(lp); h=lp.h.values
D1=net.load.p_mw.sum()
load0=np.zeros(nb)
for b,v in zip(net.load.bus,net.load.p_mw): load0[b]+=v
S=np.zeros(nb)
for b,v in zip(gen.bus,gen.p_max_mw): S[b]+=v
alpha=S/S.sum()
A1=A@(alpha*D1-load0); B1=A@(alpha-(np.arange(nb)==0))
L=lim.normal_mw.values
P=x[0]; d=x[1:1+T]; r=x[1+T:]
u=P-d+r
print('P',P,'u range',u.min(),u.max(),'0.7P',0.7*P,'1.15P',1.15*P)
print('h at 145-155', np.round(h[144:156],3))
# margins: flow - limit
F = np.outer(A1,h)+np.outer(B1,u)
slackm = L[:,None]-np.abs(F)
ii=np.unravel_index(np.argmin(slackm), slackm.shape)
print('min margin', slackm.min(), lim.branch_id[ii[0]], 'hour', ii[1]+1)
# per branch minimal margin
bm=slackm.min(axis=1)
order=np.argsort(bm)[:6]
print([(lim.branch_id[i], round(bm[i],3)) for i in order])
# hours where d>0
print('d>1e-6 hours', np.where(d>1e-6)[0]+1, np.round(d[d>1e-6],2))
print('r>1e-6 hours', np.where(r>1e-6)[0]+1, np.round(r[r>1e-6],2))
