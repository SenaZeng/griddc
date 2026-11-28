import pandapower as pp, numpy as np, pandas as pd
net=pp.from_json('network.json')
print(net.trafo.columns.tolist())
print(net.trafo[['hv_bus','lv_bus','sn_mva','vk_percent','vkr_percent','tap_pos','tap_neutral','tap_step_percent','tap_side','shift_degree','in_service']])
