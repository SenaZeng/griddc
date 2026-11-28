import pandapower as pp, numpy as np
from pandapower.pypower.makePTDF import makePTDF
net=pp.from_json('network.json')
pp.rundcpp(net, check_connectivity=False)
ppc=net['_ppc']
H=makePTDF(ppc['baseMVA'], ppc['bus'], ppc['branch'], slack=12)
print(H.shape)
print(H[:3,:])
print('compare bus0 row0 numerical 0.4370327060152959 ->', H[0,0])