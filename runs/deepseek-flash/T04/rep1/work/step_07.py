import pandapower as pp, numpy as np, pandas as pd
from pandapower.converter.pypower import to_ppc
net = pp.from_json('network.json')
ppc = to_ppc(net, mode='pf', init='flat', check_connectivity=True)
for k in ['bus','gen','branch','baseMVA']:
    print(k, ppc[k].shape if hasattr(ppc[k],'shape') else ppc[k])
print(ppc['bus'][:, :5])
print(ppc['gen'][:, :10])
print(ppc['branch'][:, :11])
print(ppc['bus'].shape[0], len(net.bus))
print(ppc['branch'][:,0], ppc['branch'][:,1])
