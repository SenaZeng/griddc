import pandapower as pp, numpy as np, pandas as pd, networkx as nx
net = pp.from_json('network.json')
from pandapower.pd2ppc import _pd2ppc
ppc, ppci = _pd2ppc(net)
print(ppci.keys())
print(ppci['branch'][:3])
print(ppci['bus'][:3])
nb=len(ppci['bus']); print('nb',nb, 'nbranch', ppci['branch'].shape)
print(np.sort(ppci['branch']['BR_X']))
