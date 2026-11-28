import pandapower as pp, numpy as np
from pandapower.pypower.makeBdc import makeBdc
from pandapower.pypower.idx_gen import GEN_BUS, PG
net0=pp.from_json('network.json'); pp.rundcpp(net0)
ppc=net0._ppc; br=ppc['branch']; bus=ppc['bus']; base=ppc['baseMVA']; nb=bus.shape[0]
gen=ppc['gen']
print('gen rows', gen.shape, gen[:,GEN_BUS], gen[:,PG])
Bbus,_,_,_,_=makeBdc(bus,br); Bb=np.array(Bbus.todense())
Pg=np.zeros(nb); np.add.at(Pg,gen[:,GEN_BUS].astype(int),gen[:,PG])
Pbus=Pg-bus[:,2]
print('Pbus', np.round(Pbus,1), Pbus.sum())
ns=list(range(1,nb)); inv=np.linalg.inv(Bb[np.ix_(ns,ns)])
th=np.zeros(nb); th[ns]=inv@Pbus[ns]/base
print('th deg', np.round(th*180/np.pi,2))
