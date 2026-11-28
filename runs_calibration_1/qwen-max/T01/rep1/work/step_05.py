import pandapower as pp, numpy as np, pandas as pd, json

net = pp.from_json('network.json')
gens = pd.read_csv('generators.csv')
limits = pd.read_csv('limits.csv')
h = pd.read_csv('load_profile.csv').iloc[0]['h']
print("sum pmax:", gens.p_max_mw.sum())
print("total load:", net.load.p_mw.sum()*h)
print(net.trafo[['hv_bus','lv_bus','sn_mva','vk_percent','tap_pos','tap_neutral','tap_step_percent','tap_step_degree','shift_degree','trafo_model']] if 'trafo_model' in net.trafo else net.trafo[['hv_bus','lv_bus','sn_mva','vk_percent','tap_pos','tap_neutral','tap_step_percent','tap_step_degree','shift_degree']])
print(net.ext_grid)
print(net.shunt)