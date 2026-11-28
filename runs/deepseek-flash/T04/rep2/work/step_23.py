import pandapower as pp, numpy as np
from pandapower.pypower.makeBdc import makeBdc
net0=pp.from_json('network.json'); pp.rundcpp(net0)
ppc=net0._ppc; br=ppc['branch']; bus=ppc['bus']; nb=bus.shape[0]
Bbus,Bf,_,_,Cft=makeBdc(bus,br)
Bb=np.array(Bbus.todense())
print(np.round(Bb[:4,:4],1))
print('row sums', np.round(Bb.sum(axis=1),6))
print('cond', np.linalg.cond(Bb[1:,1:]))
ns=list(range(1,nb)); inv=np.linalg.inv(Bb[np.ix_(ns,ns)])
print('inv diag', np.round(np.diag(inv),4))
print('br_x', np.round(br[:5,3],4), 'tap', br[:5,8], 'status', br[:5,10])
