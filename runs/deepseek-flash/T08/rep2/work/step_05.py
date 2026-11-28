import pandapower as pp, numpy as np, pandas as pd, pickle
net = pp.from_json('network.json')
print(net.gen[['bus','p_mw','max_p_mw','in_service','slack','type']])
print(net.sgen[['bus','p_mw','in_service']].to_string())
print(net.load.bus.tolist())
print(net.ext_grid[['bus','p_mw']])
# check shunt columns
print(net.shunt.columns.tolist()); print(net.shunt[['bus','p_mw','q_mvar','in_service']])
