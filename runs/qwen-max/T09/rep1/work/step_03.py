import pandapower as pp, pandas as pd, numpy as np, json
net = pp.from_json('network.json')
print(net)
print('buses', len(net.bus))
print(net.load[['bus','p_mw','in_service']])
print('gen', net.gen[['bus','p_mw','in_service']] if len(net.gen) else 'none')
print('sgen', net.sgen[['bus','p_mw','in_service']] if len(net.sgen) else 'none')
print('ext_grid', net.ext_grid)
print('line in_service', net.line.in_service.unique(), 'trafo', net.trafo.in_service.unique())
print(net.trafo[['hv_bus','lv_bus','sn_mva','vk_percent','shift_degree']] if 'shift_degree' in net.trafo else net.trafo.columns)
for t in ['shunt','ward','xward','storage','dcline','switch','impedance']:
    print(t, len(net[t]) if t in net else 'NA')