import pandapower as pp, pandas as pd
pd.set_option('display.width',250)
net = pp.from_json('network.json')
print(net.load.to_string())
print(net.sgen.to_string())
print(net.gen.to_string())
print(net.ext_grid.to_string())
print(net.shunt.to_string())
print(net.line[['from_bus','to_bus','length_km','r_ohm_per_km','x_ohm_per_km','max_i_ka','parallel','in_service']].to_string())
