import pandapower as pp, numpy as np, pandas as pd
from pandapower.pypower.makeBdc import makeBdc
from pandapower.pypower.idx_bus import BUS_TYPE, REF
net=pp.from_json('network.json')
pp.rundcpp(net)
ppc=net._ppc
base=ppc['baseMVA']
bus=ppc['bus']; branch=ppc['branch']
print('nbranch',branch.shape, 'nbus',bus.shape, base)
Bbus,Bf,Pbusinj,Pfinj=makeBdc(base,bus,branch)
print('Pbusinj max', abs(Pbusinj).max(), 'Pfinj max', abs(Pfinj).max())
ref=np.where(bus[:,BUS_TYPE]==REF)[0]; print('ref',ref)
n=bus.shape[0]
# build PTDF
Bbus=Bbus.toarray() if hasattr(Bbus,'toarray') else np.array(Bbus)
Bf=Bf.toarray() if hasattr(Bf,'toarray') else np.array(Bf)
ns=[i for i in range(n) if i not in ref]
Bred=Bbus[np.ix_(ns,ns)]
PTDF=np.zeros((branch.shape[0],n))
for i in ns:
    rhs=np.zeros(len(ns)); rhs[ns.index(i)]=1.0
    va=np.linalg.solve(Bred,rhs)
    Va=np.zeros(n); Va[ns]=va
    PTDF[:,i]=Bf@Va
# base injections
pinj=np.zeros(n)
for _,r in net.gen.iterrows(): pinj[int(r.bus)]+=r.p_mw
for _,r in net.sgen.iterrows(): pinj[int(r.bus)]+=r.p_mw
for _,r in net.load.iterrows(): pinj[int(r.bus)]-=r.p_mw*r.scaling
print('sum pinj',pinj.sum(), net.res_ext_grid.p_mw.values)
pinj[ref[0]]+= net.res_ext_grid.p_mw.values[0]
print('sum after',pinj.sum())
flows=PTDF@pinj - Pfinj
res=np.concatenate([net.res_line.p_from_mw.values, net.res_trafo.p_hv_mw.values])
print(np.c_[flows,res,flows-res][:6])
print('maxdiff',np.abs(flows-res).max())
