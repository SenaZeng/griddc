import pandapower as pp
import pandas as pd, numpy as np

net = pp.from_json('network.json')
print('gen')
print(net.gen[['name','bus','p_mw','max_p_mw','min_p_mw','in_service']].to_string())
print('sgen')
print(net.sgen[['name','bus','p_mw','max_p_mw','min_p_mw','in_service']].to_string())
print('ext_grid')
print(net.ext_grid[['name','bus','vm_pu','max_p_mw','min_p_mw','in_service']].to_string())
print('shunt')
print(net.shunt[['bus','p_mw','q_mvar','in_service']].to_string())
print('loads')
print(net.load[['bus','p_mw','in_service']].to_string())
