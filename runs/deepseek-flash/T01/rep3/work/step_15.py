import pandapower as pp, numpy as np, pandas as pd
net=pp.from_json('network.json')
print(net.trafo[['sn_mva','vk_percent','vkr_percent','tap_side','tap_neutral','tap_min','tap_max','tap_step_percent','tap_pos','parallel','shift_degree','vn_hv_kv','vn_lv_kv']].to_string())
