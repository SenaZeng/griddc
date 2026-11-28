import pandapower as pp
import numpy as np
from pandapower.pd2ppc import _pd2ppc
from pandapower.pypower.makeB import makeB
from pandapower.pypower.idx_bus import *
from pandapower.pypower.idx_brch import *

net=pp.from_json('network.json')
ppc = _pd2ppc(net)
ppci = ppc[0]
print(ppci.keys())
print('baseMVA', ppci.get('baseMVA'))
print('bus matrix shape', ppci['bus'].shape)
print(ppci['bus'])
print('branch shape', ppci['branch'].shape)
print(ppci['branch'])
B, Bf, Pbusinj, Pfinj = makeB(ppci['baseMVA'], ppci['bus'], ppci['branch'])
print('B shape', B.shape, 'Bf shape', Bf.shape)
print('Pbusinj?', Pbusinj, 'Pfinj?', Pfinj)
