import pandapower as pp, numpy as np
from pandapower.pypower.makeBdc import makeBdc
from pandapower.pypower.idx_bus import BUS_TYPE, REF

def run(netmod=None, out=None):
    net=pp.from_json('network.json')
    net._ppc=None
    if out is not None:
        if out<33: net.line.at[out,'in_service']=False
        else: net.trafo.at[out-33,'in_service']=False
    if netmod: netmod(net)
    pp.rundcpp(net)
    return net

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

net=run()
print('nbus',net._ppc['bus'].shape, 'nbranch', net._ppc['branch'].shape)
PT,Pf,Pb,br,ref=ptdf_from(net._ppc)
pinj=np.zeros(24)
for _,r in net.gen.iterrows(): pinj[int(r.bus)]+=r.p_mw
for _,r in net.sgen.iterrows(): pinj[int(r.bus)]+=r.p_mw
for _,r in net.load.iterrows(): pinj[int(r.bus)]-=r.p_mw*r.scaling
pinj[ref[0]]+=net.res_ext_grid.p_mw.values[0]
flows=PT@(pinj-Pb)+Pf
res=np.concatenate([net.res_line.p_from_mw.values, net.res_trafo.p_hv_mw.values])
print('base maxdiff',np.abs(flows-res).max())

net2=run(out=9)
print('out9 nbus',net2._ppc['bus'].shape, net2._ppc['branch'].shape)
PT2,Pf2,Pb2,br2,ref2=ptdf_from(net2._ppc)
pinj=np.zeros(24)
for _,r in net2.gen.iterrows(): pinj[int(r.bus)]+=r.p_mw
for _,r in net2.sgen.iterrows(): pinj[int(r.bus)]+=r.p_mw
for _,r in net2.load.iterrows(): pinj[int(r.bus)]-=r.p_mw*r.scaling
pinj[ref2[0]]+=net2.res_ext_grid.p_mw.values[0]
flows=PT2@(pinj-Pb2)+Pf2
res=np.concatenate([net2.res_line.p_from_mw.values, net2.res_trafo.p_hv_mw.values])
print('out9 maxdiff',np.abs(flows-res).max())
