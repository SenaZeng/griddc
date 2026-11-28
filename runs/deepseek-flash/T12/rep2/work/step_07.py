import pandapower as pp, pandas as pd, numpy as np, json
pd.set_option('display.width',250); pd.set_option('display.max_columns',60)
net = pp.from_json('network.json')
print(net.trafo[['hv_bus','lv_bus','sn_mva','vn_hv_kv','vn_lv_kv','vk_percent','vkr_percent','shift_degree','tap_side','tap_neutral','tap_pos','tap_step_percent','parallel','in_service']].to_string())
print(net.shunt.to_string())
print(net.load[['bus','p_mw']].sum())
print(net.load[['bus','p_mw']].to_string())
print(net.sgen.columns.tolist())
