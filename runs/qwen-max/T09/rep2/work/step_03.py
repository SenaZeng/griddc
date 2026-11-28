import pandapower as pp, numpy as np, pandas as pd, json

net = pp.from_json('network.json')
gens = pd.read_csv('generators.csv')
limits = pd.read_csv('limits.csv')
prof = pd.read_csv('load_profile.csv')
h = prof['h'].values
T = len(h)

print("in_service lines:", net.line.in_service.all(), "trafos:", net.trafo.in_service.all())
print(net.ext_grid)
print(net.line[['from_bus','to_bus','length_km','r_ohm_per_km','x_ohm_per_km']])
print(net.trafo[['hv_bus','lv_bus','sn_mva','vk_percent']])

total_pmax = gens.p_max_mw.sum()
Ltot = net.load.p_mw.sum()  # scaling=1
print("total pmax", total_pmax, "Ltot", Ltot)
share = gens.groupby('bus').p_max_mw.sum() / total_pmax
print(share)
# base load per bus
base_load = net.load.groupby('bus').p_mw.sum()
print(base_load)