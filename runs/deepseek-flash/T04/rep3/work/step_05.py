import pandapower as pp, numpy as np, pandas as pd
pd.set_option('display.width',200)
net = pp.from_json('network.json')
print(net.load.to_string())
print(net.gen[['bus','p_mw','max_p_mw','min_p_mw','in_service','slack','controllable']].to_string())
print(net.sgen[['bus','p_mw','max_p_mw','min_p_mw','in_service','controllable']].to_string())
print(net.ext_grid.to_string())
print(net.line[['from_bus','to_bus','length_km','r_ohm_per_km','x_ohm_per_km','c_nf_per_km','max_i_ka','parallel','df','in_service']].to_string())
