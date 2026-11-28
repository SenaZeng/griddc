import pandapower as pp, pandas as pd, numpy as np
net = pp.from_json('network.json')
print(net.res_line.columns.tolist())
print(net.res_trafo.columns.tolist())
print(net.res_bus.columns.tolist())
print(net.res_ext_grid)
print(net.res_gen.columns.tolist() if hasattr(net,'res_gen') else 'nogen')