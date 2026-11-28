import pandapower as pp
import numpy as np, pandas as pd
net = pp.from_json('network.json')
print("total load MW:", net.load.p_mw.sum())
print(net.line[['from_bus','to_bus','x_ohm_per_km','length_km','in_service','parallel']].to_string())
print(net.trafo[['hv_bus','lv_bus','xk_percent','sn_mva','tap_pos','tap_neutral','tap_step_percent','shift_degree','tap_side']].to_string())
print(net.ext_grid[['bus','vm_pu','va_degree']].to_string())
print(net.shunt.to_string())
print(net.bus.vn_kv.unique())