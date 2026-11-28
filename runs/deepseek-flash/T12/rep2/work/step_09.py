import pandapower as pp, pandas as pd, numpy as np
net = pp.from_json('network.json')
print(net.ext_grid)
net.load['p_mw']=0; net.sgen['p_mw']=0; net.gen['p_mw']=0
pp.rundcpp(net)
print(net.res_ext_grid)
print(net.res_bus.head())
print(pp.__version__)