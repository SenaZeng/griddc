import pandapower as pp, pandas as pd, numpy as np
import copy

net = pp.from_json('network.json')
slack_bus = int(net.ext_grid.bus.iloc[0])
print('slack', slack_bus)
print('res_trafo columns after dc')
n=copy.deepcopy(net); n.load['p_mw']=0; n.gen['p_mw']=0; n.sgen['p_mw']=0; n.sgen['q_mvar']=0
pp.rundcpp(n)
print(n.res_trafo.columns.tolist())
print(n.res_trafo)
print(n.res_ext_grid)
