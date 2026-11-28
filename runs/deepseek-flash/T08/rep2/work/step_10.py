import pandapower as pp, numpy as np
net = pp.from_json('network.json')
pp.rundcpp(net)
print(net.res_line.columns.tolist())
print(net.res_line.head())
print(net.res_trafo.columns.tolist())
print(net.res_bus.head())
print(net._ppc['success'] if 'success' in net._ppc else '')
