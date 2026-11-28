import pandapower as pp, pandas as pd, json
net=pp.from_json('network.json')
print(net.line[['from_bus','to_bus','length_km','r_ohm_per_km','x_ohm_per_km','parallel']].to_string())
print(net.trafo.T.to_string())
print(net.ext_grid.T.to_string())
print(net.shunt.T.to_string())
print('bus vn', net.bus.vn_kv.tolist())
