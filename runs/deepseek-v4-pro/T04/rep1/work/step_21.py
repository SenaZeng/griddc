import pandapower as pp, numpy as np
net=pp.from_json('network.json')
net.line.loc[0,'in_service']=False
pp.rundcpp(net, check_connectivity=False)
ppc=net._ppc
print('branch_is', ppc['internal']['branch_is'], ppc['internal']['branch_is'].shape)
print('branch original?', ppc['branch'][:,0:2])
print('internal branch f/t?', ppc['internal']['branch'][:,0:2])
