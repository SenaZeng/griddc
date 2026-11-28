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
h=lp.h.values; T=len(h)
lowj = np.where(B[:,None]>0,(F[:,None]-A[:,None]*h[None,:])/B[:,None],(-F[:,None]-A[:,None]*h[None,:])/B[:,None]) - 0  # P+x <= this
# careful: that gives upper bound on P+x. For lower bound on P+x: for B>0: (-F-Ah)/B ; for B<0: (F-Ah)/B
# Actually let's define g = P+x. Constraint: glo[j] <= g <= gup[j]
gup = np.where(B[:,None]>0,(F[:,None]-A[:,None]*h[None,:])/B[:,None],(-F[:,None]-A[:,None]*h[None,:])/B[:,None])
glo = np.where(B[:,None]>0,(-F[:,None]-A[:,None]*h[None,:])/B[:,None],(F[:,None]-A[:,None]*h[None,:])/B[:,None])
Gup = gup.min(axis=0)   # g <= Gup(t)  -> x <= Gup - P
Glo = glo.max(axis=0)   # g >= Glo(t)  -> x >= Glo - P
np.savez('bounds.npz', Gup=Gup, Glo=Glo, h=h)
print('Gup min/max', Gup.min(), Gup.max(), 'Glo max', Glo.max(), 'Glo min', Glo.min())
print('count h==1', (h>=0.9999).sum(), 'count h>0.99', (h>0.99).sum(), 'h>0.98', (h>0.98).sum(),'h>0.95',(h>0.95).sum())
print('Gup sorted lowest 10:', np.sort(Gup)[:10])
print('Glo sorted highest 5:', np.sort(Glo)[-5:])
