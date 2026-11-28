import numpy as np, pandas as pd, pandapower as pp, networkx as nx
from pandapower.pypower.idx_brch import F_BUS,T_BUS,BR_X,TAP
from scipy.optimize import linprog
import json

net=pp.from_json('network.json'); pp.rundcpp(net)
ppc=net._ppc; br=ppc['branch']; bus=ppc['bus']
nb=bus.shape[0]; nl=br.shape[0]
f=br[:,F_BUS].astype(int); t=br[:,T_BUS].astype(int)
x=br[:,BR_X]; tap=np.where(br[:,TAP]==0,1.0,br[:,TAP]); b=1/(x*tap)
gens=pd.read_csv('generators.csv'); lim=pd.read_csv('limits.csv')
# check branch order in limits matches ppc order
res_l=list(net.res_line.index); 
assert list(lim.branch_id[:33])==[f'line_{i}' for i in range(33)]
assert list(lim.branch_id[33:])==[f'trafo_{i}' for i in range(5)]
for k in range(nl):
    fl, tl = (net.line.from_bus[k], net.line.to_bus[k]) if k<33 else (net.trafo.hv_bus[k-33], net.trafo.lv_bus[k-33])
    assert fl==f[k] and tl==t[k], (k,fl,f[k])
load_bus=np.zeros(nb)
for _,r in net.load.iterrows(): load_bus[int(r.bus)]+=r.p_mw
print('total load', load_bus.sum())
gen_bus=gens.bus.values.astype(int); gmax=gens.p_max_mw.values; ng=len(gens)

def makeM(idx):
    C=np.zeros((len(idx),nb))
    for k,i in enumerate(idx):
        C[k,f[i]]=1.0; C[k,t[i]]=-1.0
    Bf=b[idx][:,None]*C; Bbus=C.T@Bf
    ns=[i for i in range(nb) if i!=12]
    inv=np.linalg.solve(Bbus[np.ix_(ns,ns)], np.eye(nb-1))
    M=np.zeros((len(idx),nb)); M[:,ns]=Bf[:,ns]@inv
    return M

G=np.zeros((nb,ng))
for j,bs in enumerate(gen_bus): G[bs,j]+=1.0
e1=np.zeros(nb); e1[1]=-1.0  # data center

def pinj(g,d): return -load_bus + G@g + e1*d

# connectivity check per outage
Gg=nx.MultiGraph(); Gg.add_nodes_from(range(nb))
for i in range(nl): Gg.add_edge(f[i],t[i],key=i)
conts=[]
for k in range(nl):
    idx=[i for i in range(nl) if i!=k]
    H=nx.MultiGraph(); H.add_nodes_from(range(nb))
    for i in idx: H.add_edge(f[i],t[i],key=i)
    if nx.is_connected(H): conts.append((k,idx))
print('contingencies considered', len(conts), [k for k,_ in conts])
np.save('nothing.npy',np.zeros(1))
import pickle
pickle.dump(dict(f=f,t=t,b=b,load_bus=load_bus,gen_bus=gen_bus,gmax=gmax,ng=ng,G=G,
                 normal=lim.normal_mw.values, emer=lim.emergency_mw.values, conts=conts, nb=nb, nl=nl),
            open('model.pkl','wb'))
