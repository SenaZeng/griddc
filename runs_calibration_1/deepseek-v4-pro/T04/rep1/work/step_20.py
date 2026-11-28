import pandapower as pp, numpy as np
from pandapower.pypower.makePTDF import makePTDF
from pandapower.pypower.idx_bus import BUS_TYPE, REF, BUS_I
net=pp.from_json('network.json')
pp.rundcpp(net, check_connectivity=False)
ppc=net['_ppc']
print(ppc.keys())
print('baseMVA', ppc['baseMVA'])
print('bus shape', ppc['bus'].shape)
print('branch shape', ppc['branch'].shape)
print('bus columns?', ppc['bus'].dtype, ppc['bus'].dtype.names)
print('branch dtype', ppc['branch'].dtype.names)
print(ppc['bus'][:,:8])
print(ppc['branch'][:,:10])
print('internal keys', ppc['internal'].keys())
print('internal branch_is', ppc['internal']['branch_is'])
print('gen_is', ppc['internal']['gen_is'])