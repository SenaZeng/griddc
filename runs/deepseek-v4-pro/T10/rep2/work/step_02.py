import pandapower as pp
import pandas as pd
import numpy as np

net = pp.from_json('network.json')
print(net)
print('buses', net.bus)
print('loads', net.load)
print('sgen?', net.sgen if hasattr(net,'sgen') else None)
print('gen', net.gen)
print('ext_grid', net.ext_grid)
print('line', net.line[['name','from_bus','to_bus','length_km','r_ohm_per_km','x_ohm_per_km','c_nf_per_km','max_i_ka','df','parallel','type']].head())
print('trafo', net.trafo[['name','hv_bus','lv_bus','sn_mva','vn_hv_kv','vn_lv_kv','vk_percent','vkr_percent','pfe_kw','i0_percent','shift_degree','tap_side','tap_neutral','tap_min','tap_max','tap_pos','parallel']].head())
print('limits.csv')
print(pd.read_csv('limits.csv').head())
print(pd.read_csv('limits.csv').tail())
print('generators.csv')
print(pd.read_csv('generators.csv').head())
print(pd.read_csv('generators.csv').tail())
print('load_profile.csv shape/head')
lp = pd.read_csv('load_profile.csv')
print(lp.shape, lp.columns)
print(lp.head())
print('task.json')
import json
print(json.load(open('task.json')))