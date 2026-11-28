import pandapower as pp, numpy as np, pandas as pd, copy
from pandapower.converter import to_ppc
from pandapower.pypower.makeBdc import makeBdc
from pandapower.pypower.idx_brch import F_BUS,T_BUS,BR_X
from pandapower.pypower.idx_bus import PD,BUS_I
net=pp.from_json('network.json')
gen=pd.read_csv('generators.csv'); lim=pd.read_csv('limits.csv')

def build_B():
    ppc=to_ppc(copy.deepcopy(net), init='flat')
    ppc['bus'][:,PD]=0.0
    Bbus,Bf,_=makeBdc(ppc['bus'],ppc['branch'])
    return ppc, np.asarray(Bbus.toarray()), np.asarray(Bf.toarray()), ppc['baseMVA']

ppc,Bbus,Bf,Sbase=build_B()
print(ppc['bus'][:,BUS_I])
nb=Bbus.shape[0]
# injection function
loads=net.load.groupby('bus').p_mw.sum()
Ptot=gen.p_max_mw.sum()
Ltot=float(net.load.p_mw.sum())
print('Ptot',Ptot,'Ltot',Ltot)
def injections(Pdc):
    P=np.zeros(nb)
    factor=(Ltot+Pdc)/Ptot
    for _,r in gen.iterrows():
        P[int(r.bus)] += r.p_max_mw*factor
    for b,v in loads.items():
        P[int(b)] -= v
    P[8]-=Pdc
    return P

def flows(P):
    ref=int(net.ext_grid.bus.iloc[0])
    idx=[i for i in range(nb) if i!=ref]
    Va=np.zeros(nb)
    Va[idx]=np.linalg.solve(Bbus[np.ix_(idx,idx)], P[idx])
    return Bf@Va*Sbase

# verify against pandapower rundcpp for Pdc=50
Pdc=50.0
P=injections(Pdc); F=flows(P)
n2=copy.deepcopy(net)
n2.load['p_mw']=net.load['p_mw']*1.0
n2.load.loc[len(n2.load)]= [np.nan]*len(n2.load.columns) if False else None
# add datacenter load
n2.load=pd.concat([n2.load, pd.DataFrame([{**{c:n2.load[c].iloc[0] for c in n2.load.columns}, 'bus':8,'p_mw':Pdc,'q_mvar':0.0}])],ignore_index=True)
# zero gens, replace sgen with gen injections as negative load (sgen p_mw negative)
n2.gen['p_mw']=0.0
n2.sgen['in_service']=False
factor=(Ltot+Pdc)/Ptot
for _,r in gen.iterrows():
    n2.sgen.loc[len(n2.sgen)]= {**{c:n2.sgen[c].iloc[0] for c in n2.sgen.columns}, 'bus':int(r.bus),'p_mw':-r.p_max_mw*factor,'in_service':True,'q_mvar':0.0}
pp.rundcpp(n2)
print('pp line flows'); print(n2.res_line.p_mw.values)
print('mine'); print(F[:33])
print('pp trafo'); print(n2.res_trafo.p_mw.values)
print('mine trafo'); print(F[33:])
