import pandapower as pp, json, numpy as np
net = pp.from_json('network.json')
print(net)
print(net.load)
print(net.gen)
print(net.sgen)
print(net.ext_grid)
print(net.bus)
