import pandapower as pp, numpy as np, pandas as pd
net = pp.from_json('network.json')
print(net.line[['from_bus','to_bus','length_km','r_ohm_per_km','x_ohm_per_km','c_nf_per_km','max_i_ka','df','parallel','in_service']].to_string())
print(net.trafo[['hv_bus','lv_bus','sn_mva','vn_hv_kv','vn_lv_kv','vk_percent','vkr_percent','pfe_kw','i0_percent','shift_degree','tap_side','tap_neutral','tap_min','tap_max','tap_pos','in_service']].to_string())
print(net.bus[['vn_kv']].to_string())
print('ext_grid', net.ext_grid)
print('gen', net.gen[['bus','p_mw','min_p_mw','max_p_mw','in_service']].to_string())
print('sgen', net.sgen[['bus','p_mw','min_p_mw','max_p_mw','in_service']].to_string())
print('load sum', net.load.p_mw.sum())