import numpy as np, pandas as pd, pandapower as pp
from pandapower.pypower.makeBdc import makeBdc
from pandapower.pypower.idx_bus import BUS_TYPE
net=pp.from_json('network.json')
ppc=pp.converter.to_ppc(net, calculate_voltage_angles=False, init='flat')
bus=ppc['bus']; branch=ppc['branch']
Bbus,Bf,Pbusinj,Pfinj,Cft=makeBdc(bus,branch)
nb=bus.shape[0]; nl=branch.shape[0]
slack=int(np.where(bus[:,BUS_TYPE]==3)[0][0]); ns=[i for i in range(nb) if i!=slack]
Binv=np.linalg.inv(Bbus[np.ix_(ns,ns)].toarray())
PTDF=np.zeros((nl,nb)); PTDF[:,ns]=Bf[:,ns].toarray()@Binv
units=pd.read_csv('generators.csv'); pmax=np.zeros(nb)
for b,v in units.groupby('bus')['p_max_mw'].sum().items(): pmax[int(b)]=v
bg=np.zeros(nb)
for _,row in net.load.iterrows(): bg[int(row['bus'])]+=row['p_mw']
B_total=bg.sum(); Pmax=pmax.sum(); e22=np.zeros(nb); e22[22]=1
a_bg=PTDF@(pmax*B_total/Pmax-bg)
a_dc=PTDF@(pmax/Pmax-e22)
k=9; L=131.075
print(repr(a_bg[k]), repr(a_dc[k]))
D16=(L-a_bg[k]*0.99)/a_dc[k]
D17=(L-a_bg[k]*1.0)/a_dc[k]
print('D16',repr(D16),'D17',repr(D17))
P=(D16+2*D17)/2.4
print('P exact via active set', repr(P))
d16=P-D16; d17=P-D17; d18=d17
print('d16,d17,d18',d16,d17,d18)
print('sum d', d16+d17+d18, '0.6P',0.6*P)
# check delay constraints d16 <=0.15P, d16+d17 <=0.3P, d16+d17+d18 <=0.45P (t=23 C19 <= R23=0.45P) equality? 
print('d16<=0.15P',d16,0.15*P)
print('d16+d17<=0.3P',d16+d17,0.3*P)
print('d16+d17+d18<=0.45P',d16+d17+d18,0.45*P)
print('hourly r 0.15P',0.15*P)
