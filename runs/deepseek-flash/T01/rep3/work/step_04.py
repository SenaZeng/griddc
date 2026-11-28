import pandapower as pp, numpy as np, pandas as pd
net=pp.from_json('network.json')
print(net.load[['bus','p_mw','scaling','in_service']])
print(net.sgen[['bus','p_mw','in_service']])
print(net.gen[['bus','p_mw','in_service','max_p_mw','min_p_mw']])
print(net.ext_grid[['bus','in_service']])
print(net.shunt)
print(net.trafo[['hv_bus','lv_bus','sn_mva','vk_percent','vkr_percent','tap_ratio','shift_degree','in_service']])
print(net.bus[['vn_kv','in_service']])
