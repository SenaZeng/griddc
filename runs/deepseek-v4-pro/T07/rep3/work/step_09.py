import pandapower as pp, pandas as pd
net = pp.from_json('network.json')
print(net.gen[['name','bus','p_mw','max_p_mw','in_service']].to_string())
print(net.sgen[['name','bus','p_mw','max_p_mw','in_service']].to_string())
print(net.ext_grid[['name','bus','vm_pu','max_p_mw','min_p_mw']].to_string())
