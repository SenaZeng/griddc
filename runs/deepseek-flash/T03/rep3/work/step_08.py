import pandapower as pp, pandas as pd, numpy as np
base = pp.from_json('network.json')
print(list(base.trafo.columns))
print(base.trafo[['hv_bus','lv_bus','sn_mva','vk_percent','vkr_percent','tap_pos','tap_neutral','tap_step_percent','shift_degree','in_service']])
print(list(base.line.columns))
print(base.line[['from_bus','to_bus','x_ohm_per_km','r_ohm_per_km','parallel','df','in_service']])
print(list(base.sgen.columns))
print(list(base.gen.columns))
