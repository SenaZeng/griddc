import pandapower as pp, pandas as pd, numpy as np
net=pp.from_json('network.json')
gens=pd.read_csv('generators.csv')
limits=pd.read_csv('limits.csv')
lp=pd.read_csv('load_profile.csv')
load_bus=net.load.groupby('bus')['p_mw'].sum()
total_cap=gens.p_max_mw.sum(); B=load_bus.sum()
cap_bus=gens.groupby('bus')['p_max_mw'].sum(); n=len(net.bus)
L0=np.zeros(n)
for b,v in load_bus.items(): L0[b]=v
cap=np.zeros(n)
for b,v in cap_bus.items(): cap[b]=v
e22=np.zeros(n); e22[22]=1
PTDF=np.vstack([np.load('PTDF_l.npy'), np.load('PTDF_t.npy')])
h=lp.h.values.astype(float)
coef=-PTDF@(cap/total_cap-e22)
k=9
for t in [15,16,17,18,19,20]:
    base=-PTDF@(cap/total_cap*(B*h[t])-L0*h[t])
    print('hour',t+1,'h',h[t],'base',base[k],'coef',coef[k],'qmax line9', (limits.normal_mw.values[k]-base[k])/coef[k] if coef[k]>0 else (-limits.normal_mw.values[k]-base[k])/coef[k])
