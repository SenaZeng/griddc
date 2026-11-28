import pandapower as pp, numpy as np, pandas as pd
net = pp.from_json('network.json'); gens=pd.read_csv('generators.csv')
P=gens.p_max_mw.sum(); L=net.load.p_mw.sum()
nb=len(net.bus)
inj=np.zeros(nb)
for _,r in gens.iterrows():
    p=r.gen_id.split('_'); i=int(p[-1]); kind='_'.join(p[:-1])
    bus = net.ext_grid.at[i,'bus'] if kind=='ext_grid' else net[kind].at[i,'bus']
    inj[bus]+= r.p_max_mw/P*L
inj -= net.load.p_mw.values
print('sum inj', inj.sum())
B=np.zeros((nb,nb))
def add(i,j,x_pu,tap=1.0):
    b=1/x_pu
    B[i,i]+=b/tap**2; B[j,j]+=b; B[i,j]-=b/tap; B[j,i]-=b/tap
for i,r in net.line.iterrows():
    vn=net.bus.at[r.from_bus,'vn_kv']
    zbase=vn**2/net.sn_mva
    add(r.from_bus,r.to_bus, r.x_ohm_per_km*r.length_km/zbase)
for i,r in net.trafo.iterrows():
    x=r.vk_percent/100*net.bus.at[r.hv_bus,'vn_kv']**2/r.sn_mva
    tap=1+r.tap_step_percent/100*(r.tap_pos-r.tap_neutral)
    add(r.hv_bus,r.lv_bus,x,tap)
slack=net.ext_grid.bus.values[0]
keep=[b for b in range(nb) if b!=slack]
va=np.zeros(nb)
va[keep]=np.linalg.solve(B[np.ix_(keep,keep)], inj[keep])
flow=[]
for i,r in net.line.iterrows():
    vn=net.bus.at[r.from_bus,'vn_kv']; zbase=vn**2/net.sn_mva
    x=r.x_ohm_per_km*r.length_km/zbase
    flow.append((va[r.from_bus]-va[r.to_bus])/x*100)  # MW? per-unit base 100? sn_mva
print('sn_mva',net.sn_mva, 'L',L)
print(np.round(flow,3))
