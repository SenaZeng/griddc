import pandapower as pp
import pandas as pd
net = pp.from_json('network.json')
pd.set_option('display.max_rows',200)
print('lines')
print(net.line[['from_bus','to_bus','length_km','r_ohm_per_km','x_ohm_per_km','c_nf_per_km','max_i_ka']].to_string())
print('\ntrafos')
print(net.trafo[['hv_bus','lv_bus','sn_mva','vn_hv_kv','vn_lv_kv','vk_percent','vkr_percent','pfe_kw','i0_percent','shift_degree']].to_string())
print('\nloads')
print(net.load[['bus','p_mw','q_mvar']].to_string())
print('\nshunt')
print(net.shunt)
