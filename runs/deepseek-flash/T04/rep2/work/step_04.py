import pandapower as pp, numpy as np, pandas as pd
net = pp.from_json('network.json')
print(net.load[['bus','p_mw','in_service']].to_string())
print('total load', net.load.p_mw.sum())
print(net.shunt)
print(net.ext_grid[['bus','in_service']])
pp.runpp if False else None
from pandapower.pd2ppc import _pd2ppc
net._pd2ppc() if False else None
