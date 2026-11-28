import pandapower as pp, numpy as np, pandas as pd
net = pp.from_json('network.json')
print(net)
print(net.load)
print(net.gen)
print(net.sgen)
print(net.ext_grid)
print(net.bus)
