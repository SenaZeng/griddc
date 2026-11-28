import pandapower as pp, numpy as np, pandas as pd
net = pp.from_json('network.json')
print(net.res_trafo.columns.tolist())
print(net.res_line.columns.tolist())
print(pp.__version__)
