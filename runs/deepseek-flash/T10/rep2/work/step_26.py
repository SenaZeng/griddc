import numpy as np
H=np.load('H.npy'); gen=pd.read_csv if False else None
import pandas as pd, pandapower as pp
gen=pd.read_csv('generators.csv')
net0=pp.from_json('network.json'); nb=24
Lb=np.zeros(nb)
for _,r in net0.load.iterrows(): Lb[int(r.bus)]+=r.p_mw
Ltot=Lb.sum(); s=np.zeros(nb)
for _,r in gen.iterrows(): s[int(r.bus)]+=r.p_max_mw
S=s.sum(); w=s/S-np.eye(nb)[6]; u=Ltot*s/S-Lb
A=H@u; B=H@w; F=pd.read_csv('limits.csv').normal_mw.values
h=np.load('bounds2.npz')['h']
t=6364
print('A9,B9',A[9],B[9],'h',h[t],'F',F[9])
print('Gup', (F[9]-A[9]*h[t])/B[9])
print('A series check:', (A*h[t]+B*205.21309595410628)[:12])
b=np.load('bounds2.npz'); Gup=b['Gup']
print('min Gup',Gup.min(), 'argmin',Gup.argmin()+1)
