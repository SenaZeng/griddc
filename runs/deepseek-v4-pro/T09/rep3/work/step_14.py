import pandapower as pp
import numpy as np
from pandapower.pd2ppc import _pd2ppc
net=pp.from_json('network.json')
print('line in_service', net.line.in_service.sum(), '/', len(net.line))
print('trafo in_service', net.trafo.in_service.sum(), '/', len(net.trafo))
pp.rundcpp(net, init='flat')
ppc=_pd2ppc(net); ppci=ppc[0]
print(ppci['branch'].shape)
print('internal branch mapping', ppci['internal']['branch_to_bus'])
# maybe ppc has lookup
print(ppc[0]['internal'].keys())
print(ppc[0]['internal']['branch_to_bus'])
