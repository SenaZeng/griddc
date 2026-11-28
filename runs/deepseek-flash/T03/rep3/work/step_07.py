import pandapower as pp, pandas as pd, numpy as np, networkx as nx, json
base = pp.from_json('network.json')
gen = pd.read_csv('generators.csv')
print(gen.groupby(gen.gen_id.str.split('_').str[0]).p_max_mw.sum())
print('total pmax', gen.p_max_mw.sum())
print('total load', base.load.p_mw.sum())
print(base.ext_grid)
print(base.trafo[['hv_bus','lv_bus','vk_percent','vkr_percent','tap_ratio','shift_degree','sn_mva']])
print(base.line[['from_bus','to_bus','x_ohm_per_km','r_ohm_per_km','parallel','df']])
