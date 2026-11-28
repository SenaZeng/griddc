import pandapower as pp
import pandas as pd

net = pp.from_json('network.json')
print(net)
print('buses', net.bus.index.tolist())
print('load count', len(net.load))
print(net.load[['bus','p_mw','q_mvar','in_service']].head(30))
print('sgen count', len(net.sgen))
print(net.sgen[['bus','p_mw','q_mvar','in_service']].head(40))
print('gen count', len(net.gen))
print(net.gen[['bus','p_mw','vm_pu','in_service']].head(40))
print('ext_grid count', len(net.ext_grid))
print(net.ext_grid[['bus','p_mw','vm_pu','in_service']].head())
