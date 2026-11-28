import pandapower as pp, pandas as pd, numpy as np
net=pp.from_json('network.json')
print(net)
print(net.load)
print(net.sgen)
print(net.gen)
print(net.ext_grid)
print(net.bus)