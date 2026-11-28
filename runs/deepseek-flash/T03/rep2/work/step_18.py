import pandapower as pp, numpy as np, pandas as pd
net = pp.from_json('network.json'); gens=pd.read_csv('generators.csv')
Sb=net.sn_mva; P=gens.p_max_mw.sum(); L=net.load.p_mw.sum(); nb=len(net.bus)
inj=np.zeros(nb)
for _,r in gens.iterrows():
    p=r.gen_id.split('_'); i=int(p[-1]); kind='_'.join(p[:-1])
    bus=net.ext_grid.at[i,'bus'] if kind=='ext_grid' else net[kind].at[i,'bus']
    inj[bus]+=r.p_max_mw/P*L
for i,r in net.load.iterrows(): inj[r.bus]-=r.p_mw
B=np.zeros((nb,nb)); br=[]
def add(i,j,x_pu,tap=1.0):
    b=1/x_pu; B[i,i]+=b/tap**2; B[j,j]+=b; B[i,j]-=b/tap; B[j,i]-=b/tap
for i,r in net.line.iterrows():
    vn=net.bus.at[r.from_bus,'vn_kv']; add(r.from_bus,r.to_bus,r.x_ohm_per_km*r.length_km*Sb/vn**2)
    br.append((r.from_bus,r.to_bus,r.x_ohm_per_km*r.length_km*Sb/vn**2,1.0))
for i,r in net.trafo.iterrows():
    x=r.vk_percent/100*Sb/r.sn_mva; tap=1+r.tap_step_percent/100*(r.tap_pos-r.tap_neutral)
    add(r.hv_bus,r.lv_bus,x,tap); br.append((r.hv_bus,r.lv_bus,x,tap))
slack=int(net.ext_grid.bus.values[0]); keep=[b for b in range(nb) if b!=slack]
va=np.zeros(nb); va[keep]=np.linalg.solve(B[np.ix_(keep,keep)],inj[keep])
my=np.array([(va[i]-va[j])/x/t*Sb for i,j,x,t in br])
n=pp.from_json('network.json')
for e in ['gen','sgen','ext_grid']: n[e].p_mw=0.0
for _,r in gens.iterrows():
    p=r.gen_id.split('_'); i=int(p[-1]); n['_'.join(p[:-1])].at[i,'p_mw']=r.p_max_mw/P*L
pp.rundcpp(n)
ppf=np.concatenate([n.res_line.p_from_mw.values,n.res_trafo.p_hv_mw.values])
print('maxdiff',np.abs(my-ppf).max())
print(np.round(my,4)[:10], np.round(ppf,4)[:10])
