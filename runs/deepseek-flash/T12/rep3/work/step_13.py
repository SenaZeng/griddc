import pandapower as pp, numpy as np
from pandapower.pypower.idx_bus import BUS_I, BUS_TYPE
net=pp.from_json('network.json'); pp.rundcpp(net)
print('base ppc bus types', net._ppc['bus'][:,BUS_TYPE], net._ppc['bus'][:,BUS_I])
print(net._ppc['internal'].keys())
print('branch status', net._ppc['branch'][:,10])
print('BR_X', net._ppc['branch'][:,3])
net2=pp.from_json('network.json'); net2.line.at[9,'in_service']=False
pp.rundcpp(net2)
print('out case nbus', net2._ppc['bus'].shape, 'nbranch',net2._ppc['branch'].shape)
print(net2._ppc['bus'][:,BUS_TYPE])
print(net2._ppc['branch'][:,10])
print(len(net2.res_line), len(net2.res_trafo))
