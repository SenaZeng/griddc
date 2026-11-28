import pandapower as pp, pandas as pd, numpy as np

net = pp.from_json('network.json')
print('net gen index', net.gen.index.tolist(), 'sgen index', net.sgen.index.tolist())
# clear gen and sgen
net.gen = net.gen.drop(net.gen.index)
net.sgen = net.sgen.drop(net.sgen.index)
print('after drop gen idx', net.gen.index.tolist(), 'sgen idx', net.sgen.index.tolist())
# set ext_grid p=0
net.ext_grid.loc[net.ext_grid.index[0], 'p_mw'] = 0.0
print(net.ext_grid)
# add a sgen
idx = pp.create_sgen(net, bus=0, p_mw=10, q_mvar=0, name='test')
print('created', idx)
print(net.sgen)
idx2 = pp.create_sgen(net, bus=1, p_mw=5, q_mvar=0, name='test2')
print('created', idx2)
print(net.sgen)
