import numpy as np, pandas as pd
H=np.load('H.npy')
gen=pd.read_csv('generators.csv'); lim=pd.read_csv('limits.csv'); lp=pd.read_csv('load_profile.csv')
import pandapower as pp
net=pp.from_json('network.json')
nb=24
L=np.zeros(nb)
for _,r in net.load.iterrows(): L[int(r.bus)]+=r.p_mw
Ltot=L.sum()
s=np.zeros(nb)
for _,r in gen.iterrows(): s[int(r.bus)]+=r.p_max_mw
S=s.sum()
print('Ltot',Ltot,'S',S,'s',s)
u = Ltot*s/S - L
v = s/S
print('sum u',u.sum(),'sum v',v.sum())
A = H@u; B = H@v
F = lim.normal_mw.values
print('branches with |B| small:', np.where(np.abs(B)<1e-9)[0])
for j in range(len(F)):
    print(lim.branch_id[j], round(A[j],4), round(B[j],4), F[j], round(np.abs(A[j]*lp.h.max()).max(),2))
