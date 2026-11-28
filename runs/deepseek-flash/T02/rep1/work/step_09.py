import numpy as np, pandas as pd, pandapower as pp, copy, json
from scipy.optimize import linprog
H=np.load('H.npy'); gens=pd.read_csv('generators.csv'); limits=pd.read_csv('limits.csv')
net=pp.from_json('network.json')
load_bus=np.zeros(24)
for _,r in net.load.iterrows(): load_bus[r.bus]+=r.p_mw
nu=len(gens); nb=24; nbr=H.shape[0]
A=np.zeros((nb,nu))
for j,(_,r) in enumerate(gens.iterrows()): A[r.bus,j]=1.0
pmax=gens.p_max_mw.values
n=nu+1
eps=1e-3
lim=limits.normal_mw.values-eps
c=np.zeros(n); c[-1]=-1
Aeq=np.zeros((1,n)); Aeq[0,:nu]=1.0; Aeq[0,nu]=-1.0
HA=H@A; Hl=H@load_bus
Aub=[];bub=[]
for b in range(nbr):
    row=np.zeros(n); row[:nu]=HA[b]; row[nu]=-H[b,8]
    Aub.append(row); bub.append(lim[b]+Hl[b])
    Aub.append(-row); bub.append(lim[b]-Hl[b])
bounds=[(0,pmax[j]) for j in range(nu)]+[(0,None)]
res=linprog(c,A_ub=np.array(Aub),b_ub=np.array(bub),A_eq=Aeq,b_eq=[load_bus.sum()],bounds=bounds,method='highs')
print(res.status,-res.fun)
x=res.x[:nu]
# round and adjust gen_2 (index 2) so balance holds; then check
xr=np.round(x,6)
dc=round(xr.sum()-load_bus.sum(),6)
print('dc',dc)
inj=A@xr-load_bus; inj[8]-=dc
f=H@inj
print('abs sum check', xr.sum()-load_bus.sum()-dc, 'max flow ratio', (np.abs(f)/limits.normal_mw.values).max())
disp={g:float(round(v,6)) for g,v in zip(gens.gen_id,xr)}
print(disp)
json.dump({"value":dc,"dispatch":disp},open('answer.json','w'),indent=1)
print(open('answer.json').read()[:400])
