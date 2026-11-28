import pandapower as pp, numpy as np, pandas as pd
pd.set_option('display.width',250); pd.set_option('display.max_columns',50)
net=pp.from_json('network.json')
try:
    pp.rundcpp(net)
    print("ok")
except Exception as e:
    print("err",e)
print(net.res_bus)
print(net.res_line[['p_from_mw','p_to_mw']].head())
print(net.trafo[['hv_bus','lv_bus','sn_mva','vk_percent','shift_degree','tap_side','tap_pos','tap_neutral','tap_step_percent','in_service','vn_hv_kv','vn_lv_kv']])