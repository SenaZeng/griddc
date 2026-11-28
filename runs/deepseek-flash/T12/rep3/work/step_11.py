import pandapower as pp, numpy as np, pandas as pd
from pandapower.pypower.makeBdc import makeBdc
from pandapower.pypower.idx_bus import BUS_TYPE, REF
import copy, networkx as nx

def ptdf_from(ppc):
    bus=ppc['bus']; branch=ppc['branch']
    Bbus,Bf,Pbusinj,Pfinj,Cft=makeBdc(bus,branch)
    Bbus=Bbus.toarray(); Bf=Bf.toarray()
    ref=np.where(bus[:,BUS_TYPE]==REF)[0]; n=bus.shape[0]
    ns=[i for i in range(n) if i not in ref]
    Bred=Bbus[np.ix_(ns,ns)]
    PTDF=np.zeros((branch.shape[0],n))
    for i in ns:
        rhs=np.zeros(len(ns)); rhs[ns.index(i)]=1.0
        va=np.linalg.solve(Bred,rhs)
        Va=np.zeros(n); Va[ns]=va
        PTDF[:,i]=Bf@Va
    return PTDF,np.array(Pfinj),np.array(Pbusinj),branch,ref

net=pp.from_json('network.json')
net2=pp.from_json('network.json'); net2.line.at[9,'in_service']=False
pp.rundcpp(net2)
PT2,Pf2,Pb2,br2,ref2=ptdf_from(net2._ppc)
print(br2.shape, br2[9])
pinj=np.zeros(24)
for _,r in net2.gen.iterrows(): pinj[int(r.bus)]+=r.p_mw
for _,r in net2.sgen.iterrows(): pinj[int(r.bus)]+=r.p_mw
for _,r in net2.load.iterrows(): pinj[int(r.bus)]-=r.p_mw*r.scaling
pinj[ref2[0]]+= net2.res_ext_grid.p_mw.values[0]
Q=pinj-Pb2
flows=PT2@Q+Pf2
res=np.concatenate([net2.res_line.p_from_mw.values, net2.res_trafo.p_hv_mw.values])
print('maxdiff',np.abs(flows-res).max())
