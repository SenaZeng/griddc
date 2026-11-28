import pandapower as pp, numpy as np, pandas as pd
net = pp.from_json('network.json')
gens = pd.read_csv('generators.csv'); loads = net.load[['bus','p_mw']]
Ltot=loads.p_mw.sum(); pmax=gens.p_max_mw.values; Pt=pmax.sum()
nbus=len(net.bus); sn=net.sn_mva; slack=12
branches=[]
for i,row in net.line.iterrows():
    x_ohm=row.x_ohm_per_km*row.length_km
    vn=net.bus.vn_kv.at[row.from_bus]
    branches.append(('line_%d'%i,int(row.from_bus),int(row.to_bus),x_ohm*sn/vn**2))
for i,row in net.trafo.iterrows():
    branches.append(('trafo_%d'%i,int(row.hv_bus),int(row.lv_bus),row.vk_percent/100*sn/row.sn_mva))
def dispatch(Pdc):
    p=pmax*(Ltot+Pdc)/Pt
    pinj=np.zeros(nbus)
    for g,b in zip(p,gens.bus): pinj[int(b)]+=g
    for b,v in zip(loads.bus,loads.p_mw): pinj[int(b)]-=v
    pinj[2]-=Pdc
    return p,pinj
p,pinj=dispatch(100.0)
net2=pp.from_json('network.json')
net2.gen=net2.gen.iloc[0:0]; net2.sgen=net2.sgen.iloc[0:0]; net2.load=net2.load.iloc[0:0]
for b in range(nbus): pp.create_sgen(net2,b,p_mw=float(pinj[b]))
pp.rundcpp(net2)
print(net2.res_bus[['p_mw']].T)
print('sum res_bus p', net2.res_bus.p_mw.sum())
print('slack', net2.res_ext_grid.p_mw.values)
print(np.round(net2.res_line.p_from_mw.values,3))
print(np.round(net2.res_trafo.p_hv_mw.values,3))