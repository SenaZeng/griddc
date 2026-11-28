import pandapower as pp, numpy as np
net=pp.from_json('network.json')
print(net.line[['from_bus','to_bus','x_ohm_per_km','r_ohm_per_km','parallel','length_km','in_service']].to_string())
print(net.load[['bus','p_mw']].to_string())
print(net.ext_grid.to_string())
print(net.gen[['bus','p_mw','max_p_mw','min_p_mw','in_service']].to_string())
print(net.sgen[['bus','p_mw','in_service']].to_string())
print(net.shunt.to_string())
