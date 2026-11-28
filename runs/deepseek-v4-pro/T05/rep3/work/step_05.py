import pandas as pd, numpy as np, pandapower as pp
from pandapower import rundcpp

net = pp.from_json('network.json')
gens = pd.read_csv('generators.csv')
limits = pd.read_csv('limits.csv')
load = net.load.copy()
print('background load sum', load.p_mw.sum())
Pmax_total = gens.p_max_mw.sum()
print('Pmax total', Pmax_total)
print('gen by bus sum')
gb = gens.groupby('bus')['p_max_mw'].sum()
print(gb)
print('load by bus sum')
lb = load.groupby('bus')['p_mw'].sum()
print(lb)
print('all buses', net.bus.index.tolist())
print('bus with gen and load')
for b in net.bus.index:
    print(b, 'genmax', gb.get(b,0), 'load', lb.get(b,0))
