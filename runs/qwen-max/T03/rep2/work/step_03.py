import pandapower as pp, pandas as pd, numpy as np, networkx as nx, json

net0 = pp.from_json('network.json')
gens = pd.read_csv('generators.csv')
limits = pd.read_csv('limits.csv')
h = float(pd.read_csv('load_profile.csv').h.iloc[0])
Pmax_total = gens.p_max_mw.sum()
base_load = net0.load.p_mw.sum()*h
print('total pmax', Pmax_total, 'base load', base_load)
print(net0.sgen[['bus','p_mw','in_service']])
print(net0.trafo[['hv_bus','lv_bus','x_sc_percent','sn_mva','tap_pos','tap_side','tap_step_percent','in_service']])
print(net0.line[['from_bus','to_bus','in_service']].to_string())
print('ext_grid bus', net0.ext_grid.bus.values)