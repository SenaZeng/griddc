import pandapower as pp, copy, numpy as np

net = pp.from_json('network.json')
net.load['p_mw'] = 0.0
net.load['in_service'] = False
net.sgen['in_service'] = False
net.gen['in_service'] = False
j=0
pp.create_gen(net, j, p_mw=1.0, max_p_mw=1000, min_p_mw=-1000, name='ptdf', vm_pu=1.0)
pp.rundcpp(net, trafo_model='pi', check_connectivity=False, init='flat')
print('ext_grid res')
print(net.res_ext_grid[['p_mw']])
print('line p_from head')
print(net.res_line[['from_bus','to_bus','p_from_mw']].head(10))
print('trafo')
print(net.res_trafo[['hv_bus','lv_bus','p_hv_mw']])
