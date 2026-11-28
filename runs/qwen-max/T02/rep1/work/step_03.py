import pandapower as pp, numpy as np, pandas as pd
net = pp.from_json('network.json')
print(net.load[['bus','p_mw']])
print('total load', net.load.p_mw.sum())
print(net.trafo[['hv_bus','lv_bus','shift_degree','tap_pos','vn_hv_kv','vn_lv_kv','x_percent' if 'x_percent' in net.trafo else 'vk_percent']])
print(net.line[['from_bus','to_bus','x_ohm_per_km','length_km','parallel']])
pp.rundcpp(net)
ppc = net._ppc['internal']
print(list(ppc.keys()))
print('Pbusinj', ppc['Pbusinj'])
print('Pfinj', ppc['Pfinj'])
print('bus lookups', net._pd2ppc_lookups['bus'])
print('branch lookups', net._pd2ppc_lookups['branch'])