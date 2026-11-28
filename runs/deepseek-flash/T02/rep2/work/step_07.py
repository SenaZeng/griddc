import pandapower as pp, numpy as np, pandas as pd, copy
from scipy.optimize import linprog

net = pp.from_json('network.json')
gens = pd.read_csv('generators.csv')
limits = pd.read_csv('limits.csv')
print('total load', net.load.p_mw.sum(), 'gen cap', gens.p_max_mw.sum())
print(net.ext_grid[['bus','vm_pu','in_service','max_p_mw','min_p_mw']])
print(net.bus.in_service.all())
# check islands
import networkx as nx
G=nx.Graph()
for _,r in net.line.iterrows(): G.add_edge(r.from_bus,r.to_bus)
for _,r in net.trafo.iterrows(): G.add_edge(r.hv_bus,r.lv_bus)
print(sorted(G.nodes()), nx.number_connected_components(G), [sorted(c) for c in nx.connected_components(G)])
