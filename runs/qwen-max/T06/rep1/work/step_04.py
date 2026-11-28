import pandapower as pp
import pandas as pd, numpy as np
net = pp.from_json('network.json')
print(net.load[['bus','p_mw','scaling','in_service']].to_string())
print(net.gen[['bus','p_mw','in_service']].to_string())
print(net.sgen[['bus','p_mw','in_service']].to_string())
print(net.ext_grid[['bus','p_mw']].to_string())
print(net.shunt)
print(net.trafo[['hv_bus','lv_bus','sn_mva','vk_percent','tap_pos','tap_neutral','tap_step_percent','shift_degree']].to_string())
g = pd.read_csv('generators.csv')
print(g.p_max_mw.sum())