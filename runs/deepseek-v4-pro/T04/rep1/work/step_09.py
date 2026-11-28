import pandapower as pp, numpy as np
net = pp.from_json('network.json')
pp.rundcpp(net, check_connectivity=True)
ppc = net._ppc
print(ppc['bus'][:5])
print('bus col headers maybe:')
print(ppc['bus'].dtype.names)
print(ppc['bus'])
print('gen', ppc['gen'][:])
print('branch', ppc['branch'][:5])
