import pandapower as pp, pandas as pd, numpy as np
net = pp.from_json('network.json')
print(net.sgen[['bus','p_mw','in_service']].to_string())
print(net.gen[['bus','p_mw','max_p_mw','min_p_mw','in_service','slack']].to_string())
print(net.ext_grid[['bus','p_mw','in_service']].to_string())
print(net.shunt.to_string())
print('load sum', net.load.p_mw.sum())
