import pandapower as pp, numpy as np, pandas as pd
net = pp.from_json('network.json'); gens=pd.read_csv('generators.csv')
P=gens.p_max_mw.sum(); L=net.load.p_mw.sum(); nb=len(net.bus); Sbase=net.sn_mva
inj=np.zeros(nb)
for _,r in gens.iterrows():
    p=r.gen_id.split('_'); i=int(p[-1]); kind='_'.join(p[:-1])
    bus = net.ext_grid.at[i,'bus'] if kind=='ext_grid' else net[kind].at[i,'bus']
    inj[bus]+= r.p_max_mw/P*L
for i,r in net.load.iterrows(): inj[r.bus]-=r.p_mw
print('sum inj',inj.sum())
B=np.zeros((nb,nb)); br=[]
def add(i,j,x_pu,tap=1.0):
    b=1/x_pu
    B[i,i]+=b/tap**2; B[j,j]+=b; B[i,j]-=b/tap; B[j,i]-=b/tap
for i,r in net.line.iterrows():
    vn=net.bus.at[r.from_bus,'vn_kv']; x=r.x_ohm_per_km*r.length_km/vn**2*Sbase
    add(r.from_bus,r.to_bus,x); br.append(('line_%d'%i,r.from_bus,r.to_bus,x,1.0))
for i,r in net.trafo.iterrows():
    x=r.vk_percent/100*net.bus.at[r.hv_bus,'vn_kv']**2/r.sn_mva*Sbase
    tap=1+r.tap_step_percent/100*(r.tap_pos-r.tap_neutral)
    add(r.hv_bus,r.lv_bus,x,tap); br.append(('trafo_%d'%i,r.hv_bus,r.lv_bus,x,tap))
slack=int(net.ext_grid.bus.values[0]); keep=[b for b in range(nb) if b!=slack]
va=np.zeros(nb); va[keep]=np.linalg.solve(B[np.ix_(keep,keep)], inj[keep])
mypu=np.array([(va[i]-va[j])/x/t for _,i,j,x,t in br])
mymw=mypu*Sbase
n=pp.from_json('network.json')
for e in ['gen','sgen','ext_grid']: n[e].p_mw=0.0
for _,r in gens.iterrows():
    p=r.gen_id.split('_'); i=int(p[-1]); n['_'.join(p[:-1])].at[i,'p_mw']=r.p_max_mw/P*L
pp.rundcpp(n)
pp_flow=np.concatenate([n.res_line.p_from_mw.values,n.res_trafo.p_hv_mw.values])
print(np.round(mymw,4)); print(np.round(pp_flow,4)); print('maxdiff',np.abs(mymw-pp_flow).max())
