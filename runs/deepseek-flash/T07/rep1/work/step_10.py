import pandapower as pp, pandas as pd, numpy as np
pp.create_empty_network
net0=pp.from_json('network.json')
print(net0.load.columns.tolist())
print(net0.load.iloc[0].to_dict())
