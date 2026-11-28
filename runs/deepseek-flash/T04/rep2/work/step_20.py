import pandapower as pp, numpy as np, inspect
from pandapower.pypower.makeBdc import makeBdc
from pandapower.pypower.idx_brch import F_BUS,T_BUS,BR_X,TAP
net0=pp.from_json('network.json'); pp.rundcpp(net0)
ppc=net0._ppc; br=ppc['branch']; bus=ppc['bus']; nb=bus.shape[0]; nl=br.shape[0]; base=ppc['baseMVA']
print(np.round(np.array(net0.res_line.p_from_mw.values),2)[:5], np.round(net0.res_trafo.p_hv_mw.values,2))
Bbus,Bf,Pbusinj,Pfinj,Cft=makeBdc(bus,br)
Bbus=np.array(Bbus.todense()); Bf=np.array(Bf.todense())
P=bus[:,2]
ns=list(range(1,nb)); inv=np.linalg.inv(Bbus[np.ix_(ns,ns)])
th=np.zeros(nb); th[ns]=inv@P[ns]
fl=Bf@th
print(np.round(fl,2)[:5], np.round(fl[33:],2))
print('Pbusinj', Pbusinj[:5].ravel(), 'Pfinj', Pfinj[:5])
