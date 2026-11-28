import pandapower as pp, pandas as pd, numpy as np
net = pp.from_json('network.json')
print('switch:'); print(net.switch.to_string() if len(net.switch) else 'none')
print('shunt:'); print(net.shunt.to_string())
print('trafo cols:', net.trafo[['hv_bus','lv_bus','shift_degree','tap_pos','vn_hv_kv','vn_lv_kv','vk_percent','sn_mva','in_service']].to_string())
print('ext_grid:', net.ext_grid[['bus','vm_pu','va_degree']].to_string())
print('sgen:', net.sgen[['bus','p_mw','scaling','in_service']].to_string())
print('line in_service all:', net.line.in_service.all(), 'trafo:', net.trafo.in_service.all())
print('load scaling:', net.load.scaling.unique())