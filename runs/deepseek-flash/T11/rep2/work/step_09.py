import pandapower as pp, numpy as np, pandas as pd, json, networkx as nx
net=pp.from_json('network.json'); pp.rundcpp(net)
ppci=net['_ppc']['internal']
Bbus=ppci['Bbus']; Bf=ppci['Bf']; Cft=ppci['Cft']
nb=ppci['bus'].shape[0]; nl=ppci['branch'].shape[0]
print(nb,nl, ppci['Pfinj'].max(), abs(ppci['Pfinj']).sum())
ref=12
nonref=[i for i in range(nb) if i!=ref]
Bred=Bbus[np.ix_(nonref,nonref)]
PTDF=np.zeros((nl,nb))
PTDF[:,nonref]=Bf[:,nonref]@np.linalg.inv(Bred)
print("PTDF ok", PTDF[:,ref].max(), PTDF[:,ref].min())
gens=pd.read_csv('generators.csv'); lim=pd.read_csv('limits.csv'); lp=pd.read_csv('load_profile.csv')
# check branch ordering
br=ppci['branch']
order=[]
for i in range(nl):
    f,t=int(br[i,0]),int(br[i,1])
    name=('line_%d'%i) if i<len(net.line) else ('trafo_%d'%(i-len(net.line)))
    order.append((name,f,t))
print(order[:2], order[32:])
# verify against limits csv from/to
for k,row in lim.iterrows():
    nm=row.branch_id; idx=int(nm.split('_')[1]); 
    print(nm, row.from_bus,row.to_bus, order[idx], (row.from_bus==order[idx][1] and row.to_bus==order[idx][2]))
