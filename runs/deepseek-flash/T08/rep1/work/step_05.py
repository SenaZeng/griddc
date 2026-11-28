import pandapower as pp, numpy as np, pandas as pd, json
net = pp.from_json('network.json')
print(net.sn_mva)
pd.set_option('display.width',250)
print(net.line[['from_bus','to_bus','x_ohm_per_km','length_km','parallel','in_service','df','max_i_ka']])
print(net.trafo[['hv_bus','lv_bus','vk_percent','sn_mva','shift_degree','in_service','tap_side','tap_pos','tap_step_percent','tap_neutral']])
print(net.shunt)
print(net.load[['bus','p_mw']].to_string())
