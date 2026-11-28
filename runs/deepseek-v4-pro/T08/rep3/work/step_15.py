import numpy as np, pandas as pd, pandapower as pp
from pandapower.pypower.makeBdc import makeBdc
from pandapower.pypower.idx_bus import BUS_TYPE
from scipy.optimize import linprog
# quick recompute coefficients for rigid linprog
net=pp.from_json('network.json')
ppc=pp.converter.to_ppc(net, calculate_voltage_angles=False, init='flat')
bus=ppc['bus']; branch=ppc['branch']
Bbus,Bf,Pbusinj,Pfinj,Cft=makeBdc(bus,branch)
nb=bus.shape[0]; nl=branch.shape[0]
slack=int(np.where(bus[:,BUS_TYPE]==3)[0][0]); ns=[i for i in range(nb) if i!=slack]
Binv=np.linalg.inv(Bbus[np.ix_(ns,ns)].toarray())
PTDF=np.zeros((nl,nb)); PTDF[:,ns]=Bf[:,ns].toarray()@Binv
units=pd.read_csv('generators.csv')
pmax=np.zeros(nb)
for b,v in units.groupby('bus')['p_max_mw'].sum().items(): pmax[int(b)]=v
bg=np.zeros(nb)
for _,row in net.load.iterrows(): bg[int(row['bus'])]+=row['p_mw']
B_total=bg.sum(); Pmax=pmax.sum(); e22=np.zeros(nb); e22[22]=1
a_bg=PTDF@(pmax*B_total/Pmax-bg)
a_dc=PTDF@(pmax/Pmax-e22)
normal=pd.read_csv('limits.csv')['normal_mw'].values.astype(float)
h=pd.read_csv('load_profile.csv')['h'].values.astype(float)
T=24
# rigid LP
A=[]; b=[]
for t in range(T):
    for k in range(nl):
        L=normal[k]; bgf=a_bg[k]*h[t]; dc=a_dc[k]
        A.append([dc]); b.append(L-bgf)
        A.append([-dc]); b.append(L+bgf)
res=linprog([-1], A_ub=np.array(A), b_ub=np.array(b), bounds=[(0,None)], method='highs')
print('rigid LP', -res.fun, res.success)
