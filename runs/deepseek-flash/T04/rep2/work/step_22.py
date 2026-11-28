import pandapower as pp, numpy as np
from pandapower.pypower.makeBdc import makeBdc
net0=pp.from_json('network.json'); pp.rundcpp(net0)
ppc=net0._ppc; br=ppc['branch']; bus=ppc['bus']; nb=bus.shape[0]; base=ppc['baseMVA']
Bbus,Bf,_,_,_=makeBdc(bus,br)
Bbus=np.array(Bbus.todense()); Bf=np.array(Bf.todense())
P=bus[:,2]/base
# gen injections
from pandapower.pypower.idx_gen import GEN_BUS, PG
gen=ppc['gen']; Pg=np.zeros(nb)
np.add.at(Pg, gen[:,GEN_BUS].astype(int), gen[:,PG])
Pbus=Pg-P
ns=list(range(1,nb)); inv=np.linalg.inv(Bbus[np.ix_(ns,ns)])
th=np.zeros(nb); th[ns]=inv@Pbus[ns]
fl=Bf@th*base
print(np.round(fl[:5],2), np.round(net0.res_line.p_from_mw.values[:5],2))
print(np.round(fl[33:],2), np.round(net0.res_trafo.p_hv_mw.values,2))
