import pandapower as pp, numpy as np, pandas as pd
net=pp.from_json('network.json')
pp.rundcpp(net)
print(net.res_bus.head())
print(net.res_line[['p_from_mw','p_to_mw']].head())
print(net.res_trafo[['p_hv_mw','p_lv_mw']])
ppc=net._ppc
print(type(ppc), ppc.keys() if hasattr(ppc,'keys') else '')
print(ppc['bus'])
print(ppc['branch'])
