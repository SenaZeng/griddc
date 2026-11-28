import pandapower as pp, numpy as np, pandas as pd
net = pp.from_json('network.json')
print(net.line[['r_ohm_per_km','x_ohm_per_km','parallel','df','max_i_ka']].head())
print(net.res_line.columns.tolist())
print(net2 := None)
