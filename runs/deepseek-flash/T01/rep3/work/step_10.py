import pandapower as pp, numpy as np, pandas as pd, copy
from pandapower.converter import to_ppc
from pandapower.pypower.makeBdc import makeBdc
from pandapower.pypower.idx_bus import PD,BUS_I
net=pp.from_json('network.json')
gen=pd.read_csv('generators.csv'); lim=pd.read_csv('limits.csv')
ppc=to_ppc(copy.deepcopy(net), init='flat'); ppc['bus'][:,PD]=0.0
Bbus,Bf,Pbusinj,Pfinj,Cft=makeBdc(ppc['bus'],ppc['branch'])
Bbus=Bbus.toarray(); Bf=Bf.toarray(); Sbase=ppc['baseMVA']
nb=Bbus.shape[0]
loads=net.load.groupby('bus').p_mw.sum()
Ptot=gen.p_max_mw.sum(); Ltot=float(net.load.p_mw.sum())
def injections(Pdc):
    P=np.zeros(nb); factor=(Ltot+Pdc)/Ptot
    for _,r in gen.iterrows(): P[int(r.bus)] += r.p_max_mw*factor
    for b,v in loads.items(): P[int(b)] -= v
    P[8]-=Pdc
    return P
ref=int(net.ext_grid.bus.iloc[0]); idx=[i for i in range(nb) if i!=ref]
def flows(P):
    Va=np.zeros(nb); Va[idx]=np.linalg.solve(Bbus[np.ix_(idx,idx)], P[idx])
    return Bf@Va*Sbase
Pdc=50.0; F=flows(injections(Pdc))
n2=copy.deepcopy(net)
row=dict(n2.load.iloc[0]); row.update({'bus':8,'p_mw':Pdc,'q_mvar':0.0})
n2.load=pd.concat([n2.load,pd.DataFrame([row])],ignore_index=True)
n2.gen['p_mw']=0.0; n2.sgen['in_service']=False
factor=(Ltot+Pdc)/Ptot; srow=dict(n2.sgen.iloc[0])
for _,r in gen.iterrows():
    row2=dict(srow); row2.update({'bus':int(r.bus),'p_mw':-r.p_max_mw*factor,'in_service':True,'q_mvar':0.0})
    n2.sgen=pd.concat([n2.sgen,pd.DataFrame([row2])],ignore_index=True)
pp.rundcpp(n2)
print(n2.res_line.columns.tolist())
print('max diff line', np.abs(n2.res_line.p_from_mw.values-F[:33]).max())
print('max diff trafo', np.abs(n2.res_trafo.p_hv_mw.values-F[33:]).max())
print('slack', n2.res_ext_grid.p_mw.values)
print(F[:36])
