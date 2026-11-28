import numpy as np, pandas as pd
H=np.load('H.npy')
gen=pd.read_csv('generators.csv'); lim=pd.read_csv('limits.csv'); lp=pd.read_csv('load_profile.csv')
import pandapower as pp
net=pp.from_json('network.json')
nb=24
L=np.zeros(nb)
for _,r in net.load.iterrows(): L[int(r.bus)]+=r.p_mw
Ltot=L.sum(); s=np.zeros(nb)
for _,r in gen.iterrows(): s[int(r.bus)]+=r.p_max_mw
S=s.sum(); u=Ltot*s/S-L; v=s/S
A=H@u; B=H@v; F=lim.normal_mw.values
h=lp.h.values
print('h range',h.min(),h.max(), len(h))
# rigid
# ub[j,t]: P <= (F-A h)/B if B>0 ; (-F-A h)/B if B<0
ub = np.where(B[:,None]>0, (F[:,None]-A[:,None]*h[None,:])/B[:,None], (-F[:,None]-A[:,None]*h[None,:])/B[:,None])
Pr = ub.min()
print('rigid P', Pr)
j,t = np.unravel_index(np.argmin(ub), ub.shape)
print(lim.branch_id[j], lp.hour[t], h[t], A[j],B[j],F[j], ub[j,t])
# top few binding
order=np.argsort(ub.min(axis=1))[:8]
for j in order:
    tt=np.argmin(ub[j]); print(lim.branch_id[j], 'P=%.3f'%ub[j].min(), 'at h=%.4f'%h[tt], 'B=%.4f'%B[j])
