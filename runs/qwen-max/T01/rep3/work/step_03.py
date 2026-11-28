import pandapower as pp, numpy as np, pandas as pd, json
net = pp.from_json('network.json')
print(net.bus)
print(net.load)
print(net.line[['from_bus','to_bus','in_service','length_km','x_ohm_per_km','c_nf_per_km','max_i_ka']])
print(net.trafo)
print(net.gen)
print(net.sgen)
print(net.ext_grid)