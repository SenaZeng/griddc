import pandapower as pp, numpy as np, pandas as pd
net=pp.from_json('network.json')
print(net.trafo[['hv_bus','lv_bus','sn_mva','vk_percent','vkr_percent','tap_side','tap_neutral','tap_min','tap_max','tap_step_percent','tap_pos','parallel','shift_degree']])
print(net.bus[['vn_kv']].T)
L=net.line
print(L[['from_bus','to_bus','x_ohm_per_km','length_km','parallel','df']])
print(net.bus.vn_kv[L.from_bus].values, net.bus.vn_kv[L.to_bus].values)
