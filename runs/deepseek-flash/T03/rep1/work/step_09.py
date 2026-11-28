import pandapower as pp, numpy as np, pandas as pd
net = pp.from_json('network.json')
pp.rundcpp(net)
print([k for k in net.keys() if k.startswith('_')])
try:
    ppc = net._ppc
    print(type(ppc), ppc['branch'][:3], ppc['bus'][:2])
except Exception as e:
    print('err',e)
print(net.res_bus.head())
print(net.res_ext_grid)
print(net.res_line.p_mw.values[:5])
