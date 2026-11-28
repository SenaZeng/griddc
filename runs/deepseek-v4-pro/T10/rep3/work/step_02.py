import json, pandas as pd
import pandapower as pp

net = pp.from_json('network.json')
print('net buses', net.bus.shape)
print(net.bus.head())
print('loads', net.load[['bus','p_mw']].head())
print('sgen', net.sgen[['bus','p_mw']].head() if net.sgen.shape[0] else 'no sgen')
print('gen', net.gen[['bus','p_mw']].head() if net.gen.shape[0] else 'no gen')
print('ext_grid', net.ext_grid[['bus']].head() if net.ext_grid.shape[0] else 'no ext')
print('line count', net.line.shape[0], 'trafo count', net.trafo.shape[0])
print(net.line.head())
print(net.trafo.head())
print('load sum', net.load.p_mw.sum())
print('sgen sum', net.sgen.p_mw.sum() if net.sgen.shape[0] else 0)
print('gen sum', net.gen.p_mw.sum() if net.gen.shape[0] else 0)
