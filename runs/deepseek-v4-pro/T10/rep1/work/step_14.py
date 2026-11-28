import pandapower as pp, pandas as pd, numpy as np
import inspect
print(inspect.signature(pp.rundcpp))
print(pp.__version__)
net = pp.from_json('network.json')
print('shunt', net.shunt)
print('line columns', net.line.columns.tolist())
print('trafo columns', net.trafo.columns.tolist())
print(net.line[['from_bus','to_bus','parallel','df','r_ohm_per_km','x_ohm_per_km','c_nf_per_km','max_i_ka','g_us_per_km']].to_string())
print(net.trafo[['hv_bus','lv_bus','sn_mva','vn_hv_kv','vn_lv_kv','vk_percent','vkr_percent','pfe_kw','i0_percent','shift_degree','tap_pos','tap_neutral','tap_side','tap_step_percent','parallel','df']].to_string())