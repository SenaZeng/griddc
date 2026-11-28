import pandapower as pp, pandas as pd, json
net = pp.from_json('network.json')
print(net)
print(net.bus)
print(net.load)
print(net.line[['from_bus','to_bus','length_km','x_ohm_per_km','in_service']])
print(net.trafo)
print(net.gen); print(net.sgen); print(net.ext_grid)