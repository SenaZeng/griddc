import pandas as pd, numpy as np, pandapower as pp
H=np.load('Hnum.npy')
gens=pd.read_csv('generators.csv'); net=pp.from_json('network.json'); lim=pd.read_csv('limits.csv')
Pmax_tot=gens.p_max_mw.sum(); Ltot=net.load.p_mw.sum()
alpha=gens.groupby('bus').p_max_mw.sum().reindex(range(24),fill_value=0.0).values/Pmax_tot
Lbus=net.load.groupby('bus').p_mw.sum().reindex(range(24),fill_value=0.0).values
print('alpha',np.round(alpha,4),alpha.sum())
A=H@alpha; B=H@Lbus
S=3388.34955; hh=1.0; pdc=S-hh*Ltot
Pbus=alpha*S-hh*Lbus; Pbus[0]-=pdc
print('flow via A/B', A[0]*S-B[0], 'via Pbus', (H@Pbus)[0])
print('A0,B0',A[0],B[0])
print('A',np.round(A,4)); print('B',np.round(B,2))
