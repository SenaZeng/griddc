import pandapower as pp, numpy as np, pandas as pd
print(pp.__version__)
import pandapower.pypower as ppy
print([x for x in dir(ppy) if 'make' in x or 'PTDF' in x or 'LODF' in x])
from pandapower.pypower.makePTDF import makePTDF
from pandapower.pypower.makeLODF import makeLODF
net=pp.from_json('network.json')
print(net.sn_mva)
print(net.trafo[['hv_bus','lv_bus','sn_mva','vk_percent','shift_degree','tap_side','tap_pos','tap_neutral','tap_step_percent','in_service']])
# try _pd2ppc
from pandapower.pd2ppc import _pd2ppc
ppc, ppci = _pd2ppc(net)
print(ppci.keys())
print(ppci['branch'].shape, ppci['bus'].shape)
print(ppci['branch'][:3], ppci['branch'][-6:])