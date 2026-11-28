import pandapower as pp, pandas as pd
pd.set_option('display.width',250)
net = pp.from_json('network.json')
print(net.line[['from_bus','to_bus','length_km','r_ohm_per_km','x_ohm_per_km','c_nf_per_km','max_i_ka','parallel','in_service','df','g_us_per_km']].to_string())
print(net.trafo[['hv_bus','lv_bus','sn_mva','vn_hv_kv','vn_lv_kv','vk_percent','vkr_percent','pfe_kw','i0_percent','shift_degree','tap_side','tap_pos','tap_neutral','tap_min','tap_max','tap_step_percent','in_service']].to_string())
print(net.load[['bus','p_mw','q_mvar','in_service']].to_string())
print(net.sgen[['bus','p_mw','q_mvar','in_service','scaling']].to_string())
print(net.ext_grid)
import numpy as np
print('total load p', net.load.p_mw.sum())
