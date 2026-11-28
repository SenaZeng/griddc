import pandapower as pp
import pandas as pd
pd.set_option('display.max_columns', None)
pd.set_option('display.width', 250)
pd.set_option('display.max_rows', None)
net = pp.from_json('network.json')
print('line columns', net.line.columns.tolist())
print(net.line[['from_bus','to_bus','length_km','r_ohm_per_km','x_ohm_per_km','c_nf_per_km','max_i_ka','parallel','in_service']].to_string())
print('\ntrafo columns', net.trafo.columns.tolist())
print(net.trafo[['hv_bus','lv_bus','sn_mva','vn_hv_kv','vn_lv_kv','vk_percent','vkr_percent','pfe_kw','i0_percent','shift_degree','tap_side','tap_neutral','tap_min','tap_max','tap_pos','parallel','in_service']].to_string())
print('\next_grid')
print(net.ext_grid.to_string())
print('\nload sum', net.load.p_mw.sum())
# full load bus list maybe bus not in load
print('load buses count', len(net.load))
print('any sgen at buses not in generators?')
