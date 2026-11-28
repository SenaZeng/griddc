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
def solve(pinj, brs, slack=12):
    B=np.zeros((nbus,nbus))
    for nm,f,t,x in brs:
        bb=1/x; B[f,f]+=bb;B[t,t]+=bb;B[f,t]-=bb;B[t,f]-=bb
    keep=[i for i in range(nbus) if i!=slack]
    th=np.zeros(nbus); th[keep]=np.linalg.solve(B[np.ix_(keep,keep)],pinj[keep]/sn)
    return {nm:(th[f]-th[t])/x*sn for nm,f,t,x in brs}
p,pinj=dispatch(100.0)
fm=solve(pinj,branches)
net2=pp.from_json('network.json')
net2.gen=net2.gen.iloc[0:0]; net2.sgen=net2.sgen.iloc[0:0]; net2.load=net2.load.iloc[0:0]
for b in range(nbus): pp.create_sgen(net2,b,p_mw=float(pinj[b]))
pp.rundcpp(net2)
for i in range(33):
    d=net2.res_line.p_from_mw.iloc[i]-fm['line_%d'%i]
    print('line_%d'%i, round(net2.res_line.p_from_mw.iloc[i],3), round(fm['line_%d'%i],3), round(d,4))
for i in range(5):
    print('trafo_%d'%i, round(net2.res_trafo.p_hv_mw.iloc[i],3), round(fm['trafo_%d'%i],3), round(net2.res_trafo.p_hv_mw.iloc[i]-fm['trafo_%d'%i],4))