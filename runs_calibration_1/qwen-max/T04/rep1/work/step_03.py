import pandapower as pp
import numpy as np, pandas as pd, json, networkx as nx

net = pp.from_json('network.json')
limits = pd.read_csv('limits.csv')
gens = pd.read_csv('generators.csv')
print(net.load.to_string())
print(net.line[['from_bus','to_bus','x_ohm_per_km','length_km','in_service','num_parallel']].to_string())
print(net.trafo[['hv_bus','lv_bus','xk_percent','sn_mva','tap_pos','tap_neutral','tap_step_percent','shift_degree']].to_string())
print(net.ext_grid.to_string())
print(net.shunt.to_string())