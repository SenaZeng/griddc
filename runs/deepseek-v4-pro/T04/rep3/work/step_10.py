import pandapower as pp
net = pp.from_json('network.json')
net.load['p_mw'] = 0.0
net.load['in_service'] = False
net.sgen['in_service'] = False
net.gen['in_service'] = False
pp.create_gen(net, 0, p_mw=1.0, max_p_mw=1000, min_p_mw=-1000, name='ptdf', vm_pu=1.0)
pp.rundcpp(net, trafo_model='pi', check_connectivity=False, init='flat')
print(net.res_line.columns.tolist())
print(net.res_line[['p_from_mw','p_to_mw']].head())
print(net.res_trafo.columns.tolist())
print(net.res_trafo[['p_hv_mw','p_lv_mw']])
