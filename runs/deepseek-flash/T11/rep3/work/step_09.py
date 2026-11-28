import pandapower as pp, numpy as np
net = pp.from_json('network.json')
pp.rundcpp(net)
print(net.res_trafo.columns.tolist())
print(net.res_line.columns.tolist())
print(net.res_trafo.head())
