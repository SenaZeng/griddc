import pandapower as pp, pandas as pd, numpy as np
net = pp.from_json('network.json')
print(net.shunt)
print(net.sgen[['bus','p_mw','max_p_mw','min_p_mw','in_service']])
print(net.gen[['bus','p_mw','max_p_mw','min_p_mw','in_service']])
g=pd.read_csv('generators.csv')
print(g)
print("sum pmax", g.p_max_mw.sum())
