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
S=s.sum()
u = Ltot*s/S - L          # coefficient of h
w = s/S - np.eye(nb)[6]   # coefficient of (P+x): generation share minus datacenter at bus 6
A=H@u; B=H@w; F=lim.normal_mw.values
print('sum u',u.sum(),'sum w',w.sum())
h=lp.h.values; T=len(h)
gup = np.where(B[:,None]>0,(F[:,None]-A[:,None]*h[None,:])/B[:,None],(-F[:,None]-A[:,None]*h[None,:])/B[:,None])
glo = np.where(B[:,None]>0,(-F[:,None]-A[:,None]*h[None,:])/B[:,None],(F[:,None]-A[:,None]*h[None,:])/B[:,None])
Gup=gup.min(axis=0); Glo=glo.max(axis=0)
np.savez('bounds2.npz',Gup=Gup,Glo=Glo,h=h)
print('Gup min',Gup.min(),'max',Gup.max(),'Glo max',Glo.max())
o=np.argsort(Gup)[:6]
print('tightest hours', o+1, np.round(Gup[o],3), np.round(h[o],4))
for t in o:
    j=np.argmin(gup[:,t]); print(' hour',t+1,lim.branch_id[j])
print('rigid',Gup.min())
