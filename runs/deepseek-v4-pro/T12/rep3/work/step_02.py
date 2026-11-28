import pandapower as pp
import pandas as pd, numpy as np, json, os

net = pp.from_json('network.json')
print(net)
print('buses', net.bus)
print('loads', net.load[['bus','p_mw']] if 'p_mw' in net.load else net.load)
print('gen', net.gen[['bus','p_mw','max_p_mw']] if 'max_p_mw' in net.gen else net.gen)
print('ext_grid', net.ext_grid)
print('line count', len(net.line), 'trafo count', len(net.trafo))
print('line', net.line[['from_bus','to_bus','length_km','max_i_ka','in_service']].head())
print('trafo', net.trafo[['hv_bus','lv_bus','sn_mva','in_service']].head())

gens = pd.read_csv('generators.csv')
limits = pd.read_csv('limits.csv')
profile = pd.read_csv('load_profile.csv')
task = json.load(open('task.json'))
print('\ngens', gens.head(), gens.dtypes, gens.shape)
print('\nlimits', limits.head(), limits.dtypes, limits.shape)
print('\nprofile', profile.head(), profile.dtypes, profile.shape)
print('\ntask', task)
