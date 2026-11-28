import pandapower as pp, numpy as np
net2=pp.from_json('network.json')
print('has _ppc before run:', hasattr(net2,'_ppc'))
net2.line.at[9,'in_service']=False
pp.rundcpp(net2)
print(net2._ppc['bus'][:,:5])
print(net2._ppc['internal']['buses_ord_bfs_nets'])
print(net2._ppc['internal']['ref'])
print(net2.converged if hasattr(net2,'converged') else '')
print(net2.res_bus)
