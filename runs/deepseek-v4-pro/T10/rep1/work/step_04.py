import pandapower as pp, pandas as pd, numpy as np
net = pp.from_json('network.json')
print('load by bus:')
print(net.load.groupby('bus').p_mw.sum().to_string())
print('gen by bus:')
print(net.gen.groupby('bus').p_mw.sum().to_string() if len(net.gen) else 'none')
print('sgen by bus:')
print(net.sgen.groupby('bus').p_mw.sum().to_string() if len(net.sgen) else 'none')
print('ext_grid', net.ext_grid[['name','bus','vm_pu','p_mw','min_p_mw','max_p_mw']])
print('line count', len(net.line), 'trafo count', len(net.trafo))
print(net.bus[['name','vn_kv']].to_string())
# print full loads
print(net.load[['bus','p_mw','q_mvar']].to_string())