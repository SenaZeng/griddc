import pandapower as pp, numpy as np, pandas as pd
net=pp.from_json('network.json')
pp.rundcpp(net, check_connectivity=False)
look=net._pd2ppc_lookups
for k,v in look.items(): print(k, v)
print('branch lookup len', len(look['branch']))
print(net._ppc['internal']['branch'].shape)
print(net._ppc['internal']['branch'][:5])
print('ppc branch columns F_BUS T_BUS BR_X etc')
# print idx constants
from pandapower.pypower.idx_brch import F_BUS,T_BUS,BR_X,TAP,SHIFT,BR_STATUS
print(F_BUS,T_BUS,BR_X,TAP,SHIFT,BR_STATUS)
