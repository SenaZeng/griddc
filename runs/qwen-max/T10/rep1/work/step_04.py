import pandapower as pp, pandas as pd, numpy as np
net = pp.from_json('network.json')
pd.set_option('display.width',200)
print(net.gen[['bus','p_mw','in_service','scaling']])
print(net.sgen[['bus','p_mw','in_service','scaling']])
print(net.load[['bus','p_mw','scaling','in_service']].to_string())
print('total load', net.load.p_mw.sum())
print([t for t in net.keys() if isinstance(net[t], pd.DataFrame) and len(net[t])>0])