import pandapower as pp, numpy as np
from pandapower.pd2ppc import _pd2ppc
from pandapower.pypower.idx_brch import *
net=pp.from_json('network.json')
pp.rundcpp(net, init='flat')
ppci=_pd2ppc(net)[0]
print('shifts', ppci['branch'][:, SHIFT].max(), ppci['branch'][:, SHIFT].min())
print('taps', np.unique(ppci['branch'][:, TAP]))
print('r,x ratios')
print(ppci['branch'][:, [F_BUS,T_BUS,BR_X,TAP,SHIFT]])
