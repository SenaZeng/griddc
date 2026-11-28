import pandas as pd, pandapower as pp
g = pd.read_csv('generators.csv')
print(g.to_string())
net = pp.from_json('network.json')
print(net.gen.to_string())
print(net.sgen.to_string())
print(net.trafo[['hv_bus','lv_bus','sn_mva','vk_percent','tap_pos','tap_neutral','tap_step_percent','tap_side']].to_string())
print(net.line[['from_bus','to_bus','length_km','r_ohm_per_km','x_ohm_per_km','in_service']].to_string())
print(net.load[['bus','p_mw','in_service']].to_string())