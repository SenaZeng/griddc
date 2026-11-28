import pandapower as pp
import pandas as pd

net = pp.from_json('network.json')
print('--- load ---')
print(net.load[['bus','p_mw','q_mvar','scaling','in_service']].to_string())
print('--- gen ---')
print(net.gen[['bus','p_mw','min_p_mw','max_p_mw','in_service']].to_string())
print('--- sgen ---')
print(net.sgen[['bus','p_mw','q_mvar','min_p_mw','max_p_mw','in_service']].to_string())
print('--- ext_grid ---')
print(net.ext_grid[['bus','vm_pu','va_degree','in_service','max_p_mw','min_p_mw']].to_string())
print('sum load MW', net.load.p_mw.sum())
print('sum gen', net.gen.p_mw.sum(), 'sgen', net.sgen.p_mw.sum())
print('sum max gen csv', pd.read_csv('generators.csv').p_max_mw.sum())
print('sum max net gen', net.gen.max_p_mw.sum() if 'max_p_mw' in net.gen else '?', 'sgen max', net.sgen.max_p_mw.sum())
