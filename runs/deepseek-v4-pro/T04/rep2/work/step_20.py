import pandapower as pp, numpy as np, pandas as pd, json
net=pp.from_json('network.json')
print('total load', net.load.p_mw.sum())
print('load per bus')
print(net.load.groupby('bus').p_mw.sum().reindex(range(24), fill_value=0).to_dict())
print('total pmax', pd.read_csv('generators.csv').p_max_mw.sum())
print(pd.read_csv('generators.csv').to_string())
