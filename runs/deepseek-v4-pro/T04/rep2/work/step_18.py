import pandapower as pp, numpy as np, copy
net=pp.from_json('network.json')
net.line.loc[0,'in_service']=False
pp.rundcpp(net, check_connectivity=False)
print('lookup', net._pd2ppc_lookups['branch'])
print('ppc branch shape', net._ppc['internal']['branch'].shape)
print(net._ppc['internal']['branch'][:3,0:6])
print('res_line index', net.res_line.index.tolist()[:5])
print('Bf shape', net._ppc['internal']['Bf'].shape)
