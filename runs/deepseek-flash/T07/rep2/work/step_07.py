import pandapower as pp, pandas as pd, numpy as np, copy
pd.set_option('display.width',200); pd.set_option('display.max_columns',50)
net=pp.from_json('network.json')
print(net.line[['from_bus','to_bus','length_km','r_ohm_per_km','x_ohm_per_km','parallel','in_service']].to_string())
print('buses referenced by branch:', sorted(set(list(net.line.from_bus)+list(net.line.to_bus)+list(net.trafo.hv_bus)+list(net.trafo.lv_bus))))
print('elements at bus24:', net.load.bus.eq(24).any(), net.sgen.bus.eq(24).any(), net.gen.bus.eq(24).any())
print(net.sgen[['bus','p_mw','max_p_mw','controllable','in_service']].to_string())
print(net.gen[['bus','p_mw','max_p_mw','min_p_mw','in_service']].to_string())
print(net.ext_grid[['bus','max_p_mw','in_service']].to_string())
