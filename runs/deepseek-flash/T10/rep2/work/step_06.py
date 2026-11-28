import pandapower as pp, numpy as np, pandas as pd
pd.set_option('display.width',250); pd.set_option('display.max_columns',60)
net = pp.from_json('network.json')
print(net.trafo.T)
print(net.line[['from_bus','to_bus','parallel','in_service','max_loading_percent']].T)
