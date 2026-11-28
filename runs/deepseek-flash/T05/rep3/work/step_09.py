import pandapower as pp, numpy as np, pandas as pd
net = pp.from_json('network.json')
print(net.shunt.T)
print(net.trafo[['pfe_kw','i0_percent','shift_degree']])
