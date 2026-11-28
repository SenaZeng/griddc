import pandapower as pp, numpy as np
net=pp.from_json('network.json')
print('line index', net.line.index.tolist())
print('before', net.line.loc[0,'in_service'])
net.line.loc[0,'in_service']=False
print('after set', net.line.loc[0,'in_service'])
pp.rundcpp(net, check_connectivity=False)
print('after run', net.line.loc[0,'in_service'])
print('ppc branch first', net._ppc['branch'][0,:2])
print('res_line shape', net.res_line.shape)
print(net.res_line.index.tolist())
