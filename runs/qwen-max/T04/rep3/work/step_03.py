import pandapower as pp, numpy as np, pandas as pd, json
net = pp.from_json('network.json')
print(net.bus.shape, net.line.shape, net.trafo.shape)
print(net.load)
print(net.ext_grid)
print(net.trafo[['hv_bus','lv_bus','sn_mva','vk_percent','shift_degree','tap_pos','tap_neutral','tap_step_degree']])
print(net.line[['from_bus','to_bus','length_km','r_ohm_per_km','x_ohm_per_km','in_service']])
print('gen table:', net.gen)
print('sgen:', net.sgen.head(30))