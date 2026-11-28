import pandapower as pp, numpy as np
from pandapower.pypower.makeBdc import makeBdc
net = pp.from_json('network.json')
pp.rundcpp(net)
ppc = net._ppc
print(ppc['branch'].shape, ppc['bus'].shape)
bus=ppc['bus']; br=ppc['branch']; nb=len(bus); nl=br.shape[0]
print(nb,nl)
Bbus,Bf,_,_,_ = makeBdc(bus,br)
print(np.array(Bbus.todense()).shape, np.array(Bf.todense()).shape)
print(br[:,0].astype(int).max(), br[:,1].astype(int).max())
