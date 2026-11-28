import pandapower as pp, numpy as np, pandas as pd
from pandapower.pypower.makeBdc import makeBdc
from pandapower.pypower.idx_bus import BUS_TYPE, REF
import json, copy, networkx as nx

def system(net, out=None):
    net2=copy.deepcopy(net)
    if out is not None:
        if out<33: net2.line.at[out,'in_service']=False
        else: net2.trafo.at[out-33,'in_service']=False
    ppc=net2._pd2ppc(ppc=None)[1] if False else None
    ppc=net2._ppc
    # need to rebuild ppc
    net2._pd2ppc()
    ppc=net2._ppc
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
    return PTDF, np.array(Pfinj), np.array(Pbusinj), branch, ref

net=pp.from_json('network.json')
pp.rundcpp(net)
PT,Pf,Pb,br,ref=system(net)
# validate outage with pandapower
net2=pp.from_json('network.json'); net2.line.at[9,'in_service']=False
pp.rundcpp(net2)
PT2,Pf2,Pb2,br2,ref2=system(net2,out=9)
print(br2[9], br2.shape)
pinj=np.zeros(24)
for _,r in net2.gen.iterrows(): pinj[int(r.bus)]+=r.p_mw
for _,r in net2.sgen.iterrows(): pinj[int(r.bus)]+=r.p_mw
for _,r in net2.load.iterrows(): pinj[int(r.bus)]-=r.p_mw*r.scaling
pinj[ref2[0]]+= net2.res_ext_grid.p_mw.values[0]
Q=pinj-Pb2
flows=PT2@Q+Pf2
res=np.concatenate([net2.res_line.p_from_mw.values, net2.res_trafo.p_hv_mw.values])
print('nbranch in model',br2.shape, 'res len',len(res))
print('maxdiff',np.abs(flows-res).max())
