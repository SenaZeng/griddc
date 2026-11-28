import pandapower as pp, pandas as pd, numpy as np, json

net = pp.from_json('network.json')
gen = pd.read_csv('generators.csv')
lim = pd.read_csv('limits.csv')

print("loads:\n", net.load[['bus','p_mw']])
print("gen:\n", net.gen[['bus','p_mw']])
print("sgen:\n", net.sgen[['bus','p_mw']])
print("ext:\n", net.ext_grid[['bus']])
print("trafo:\n", net.trafo[['hv_bus','lv_bus','shift_degree','sn_mva','vk_percent','parallel']])
print(net.line[['from_bus','to_bus','length_km','x_ohm_per_km','parallel','in_service']].head(40))
print("pmax total", gen.p_max_mw.sum())