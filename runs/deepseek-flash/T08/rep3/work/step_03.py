import pandapower as pp, json, numpy as np, pandas as pd
print(pp.__version__)
net = pp.from_json('network.json')
print(net)
