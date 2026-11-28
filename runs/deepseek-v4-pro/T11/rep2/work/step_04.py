import pandapower as pp, pandas as pd
net = pp.from_json('network.json')
print(net.gen[['name','bus','p_mw','max_p_mw','min_p_mw','slack','in_service']].to_string())
print('sgen count', len(net.sgen))
print(net.sgen[['name','bus','p_mw','max_p_mw','min_p_mw','in_service']].to_string())
print('ext_grid')
print(net.ext_grid.to_string())
print('load count', len(net.load))
print(net.load[['name','bus','p_mw','in_service']].to_string())
