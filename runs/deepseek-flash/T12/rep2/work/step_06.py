import pandapower as pp, pandas as pd, numpy as np
pd.set_option('display.width',250); pd.set_option('display.max_columns',60)
net = pp.from_json('network.json')
print(list(net.line.columns))
print(list(net.trafo.columns))
print(net.line.to_string())
