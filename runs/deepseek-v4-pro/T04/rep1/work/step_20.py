import pandapower as pp, numpy as np
net=pp.from_json('network.json')
net.line.loc[0,'in_service']=False
pp.rundcpp(net, check_connectivity=False)
ppc=net._ppc
print('Bf shape', ppc['internal']['Bf'].shape)
print('branch shape', ppc['branch'].shape)
print('branch status col?', ppc['branch'][:,10])
# For base shape?
net2=pp.from_json('network.json')
pp.rundcpp(net2, check_connectivity=False)
print('base Bf shape', net2._ppc['internal']['Bf'].shape, 'branch', net2._ppc['branch'].shape)
