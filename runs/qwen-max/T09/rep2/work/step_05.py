import pandapower as pp, numpy as np, pandas as pd
net = pp.from_json('network.json')
print(net.gen[['bus','p_mw','in_service','scaling']])
print(net.sgen[['bus','p_mw','in_service','scaling']])
print(net.load[['bus','p_mw','in_service','scaling']])