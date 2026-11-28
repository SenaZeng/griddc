import pandapower as pp, pandas as pd, numpy as np
net0 = pp.from_json('network.json')
n=net0.deepcopy()
n.load['p_mw']=0.0; n.sgen['p_mw']=0.0; n.gen['p_mw']=0.0
pp.create_sgen(n,3,p_mw=100.0)
pp.rundcpp(n)
print(n.res_sgen)
print(n.res_ext_grid)
print(n.res_line.p_from_mw.abs().sum())
print(n.sgen)
