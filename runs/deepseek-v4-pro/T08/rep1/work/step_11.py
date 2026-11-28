import pandas as pd, numpy as np, json
# Recompute rigid binding for P=77.776875
net=pd.read_csv('generators.csv')  # placeholder not needed
# Let's load saved arrays? Not saved base/coef. Recompute quickly.
import pandapower as pp
net=pp.from_json('network.json')
gens=pd.read_csv('generators.csv')
limits=pd.read_csv('limits.csv')
lp=pd.read_csv('load_profile.csv')
load_bus=net.load.groupby('bus')['p_mw'].sum()
total_cap=gens.p_max_mw.sum(); B=load_bus.sum()
cap_bus=gens.groupby('bus')['p_max_mw'].sum()
n=len(net.bus)
L0=np.zeros(n)
for b,v in load_bus.items(): L0[b]=v
cap=np.zeros(n)
for b,v in cap_bus.items(): cap[b]=v
e22=np.zeros(n); e22[22]=1
PTDF=np.vstack([np.load('PTDF_l.npy'), np.load('PTDF_t.npy')])
h=lp.h.values.astype(float)
coef=-PTDF@(cap/total_cap-e22)
P=77.7768750000001
for t in range(24):
    base=-PTDF@(cap/total_cap*(B*h[t]) - L0*h[t])
    flows=base+coef*P
    viol=np.abs(flows)-limits.normal_mw.values
    maxv=viol.max()
    bind=np.where(np.abs(viol)<1e-5)[0]
    if maxv>-1e-5 or len(bind):
        print('hour',t+1,'max_viol',maxv,'bind',bind, 'flow', flows[bind], 'limit', limits.normal_mw.values[bind])
