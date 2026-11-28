import pandapower as pp, numpy as np, pandas as pd
net = pp.from_json('network.json')
pd.set_option('display.width',200)
print(net.load[['bus','p_mw','q_mvar','in_service']].to_string())
print(net.gen[['bus','p_mw','max_p_mw','min_p_mw','in_service','slack']].to_string())
print(net.sgen[['bus','p_mw','in_service']].to_string())
print(net.ext_grid.to_string())
print(net.line[['from_bus','to_bus','x_ohm_per_km','length_km','in_service']].to_string())
