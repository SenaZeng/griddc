import pandapower as pp, pandas as pd, numpy as np, networkx as nx
net = pp.from_json('network.json')
print(list(net.line.columns))
print(net.line[['from_bus','to_bus','r_ohm_per_km','x_ohm_per_km','length_km','parallel','in_service']].to_string())
print(net.trafo[['hv_bus','lv_bus','vk_percent','vkr_percent','sn_mva','vn_hv_kv','vn_lv_kv','shift_degree','tap_pos','tap_side','tap_neutral','tap_step_percent','in_service']].to_string())
