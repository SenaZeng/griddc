import pandapower as pp, copy, numpy as np

net = pp.from_json('network.json')
net.load['p_mw'] = 0.0
net.sgen['p_mw'] = 0.0
net.gen['p_mw'] = 0.0
# for column bus 0
j=0
pp.create_gen(net, j, p_mw=1.0, max_p_mw=1000, min_p_mw=-1000, name='ptdf')
pp.rundcpp(net, trafo_model='pi', check_connectivity=False, init='flat')
print(net.res_line[['from_bus','to_bus','p_from_mw']].head())
print(net.res_trafo[['hv_bus','lv_bus','p_hv_mw']])
print('res ext_grid', net.res_ext_grid[['p_mw']])
