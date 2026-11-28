import numpy as np, pandas as pd, json
from scipy.optimize import linprog
H=np.load('H.npy')
gens=pd.read_csv('generators.csv'); limits=pd.read_csv('limits.csv')
buses=list(range(24)); bidx={b:i for i,b in enumerate(buses)}
net_load = pd.read_json('network.json') # skip
import pandapower as pp
net=pp.from_json('network.json')
load_bus=np.zeros(24)
for _,r in net.load.iterrows(): load_bus[bidx[r.bus]]+=r.p_mw
nu=len(gens); nb=24; nbr=H.shape[0]
A=np.zeros((nb,nu))
for j,(_,r) in enumerate(gens.iterrows()): A[bidx[r.bus],j]=1.0
pmax=gens.p_max_mw.values
# variables x = [P_g (nu), Pdc]
n=nu+1
c=np.zeros(n); c[-1]=-1
Aeq=np.zeros((1,n)); Aeq[0,:nu]=1.0; Aeq[0,nu]=-1.0
beq=[load_bus.sum()]
Aub=[]; bub=[]
HA=H@A  # nbr x nu
Hl=H@load_bus
for b in range(nbr):
    lim=limits.normal_mw.values[b]
    row=np.zeros(n); row[:nu]=HA[b]; row[nu]=-H[b,bidx[8]]
    Aub.append(row); bub.append(lim+Hl[b])
    Aub.append(-row); bub.append(lim-Hl[b])
bounds=[(0,pmax[j]) for j in range(nu)]+[(0,None)]
res=linprog(c,A_ub=np.array(Aub),b_ub=np.array(bub),A_eq=Aeq,b_eq=beq,bounds=bounds,method='highs')
print(res.status,res.message, -res.fun)
x=res.x
print(dict(zip(gens.gen_id, np.round(x[:nu],4))))
print('dc',x[-1])
