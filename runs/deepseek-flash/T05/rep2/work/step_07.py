import pandapower as pp, pandas as pd, numpy as np
net = pp.from_json('network.json')
print(net.ext_grid.to_string())
print(net.shunt.to_string())
g = pd.read_csv('generators.csv')
print('pmax sum', g.p_max_mw.sum(), 'load', net.load.p_mw.sum())
print(g.groupby('bus').p_max_mw.sum())
