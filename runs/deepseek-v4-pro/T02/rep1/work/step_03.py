import pandapower as pp
import pandas as pd
from pathlib import Path
net=pp.from_json('network.json')
print('buses', len(net.bus), net.bus.index.tolist())
print(net.bus[['vn_kv','zone','in_service']].to_string())
print('ext_grid:')
print(net.ext_grid[['bus','vm_pu','va_degree','slack','in_service']].to_string())
print('gen:')
print(net.gen[['bus','p_mw','min_p_mw','max_p_mw','slack','in_service']].to_string())
print('sgen:')
print(net.sgen[['bus','p_mw','min_p_mw','max_p_mw','in_service']].to_string())
print('load:')
print(net.load[['bus','p_mw','q_mvar','const_z_percent','const_i_percent','in_service']].to_string())
limits=pd.read_csv('limits.csv')
print('limits full:')
print(limits.to_string())
