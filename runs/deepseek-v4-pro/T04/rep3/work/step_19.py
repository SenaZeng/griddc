import pandapower as pp, copy
net0=pp.from_json('network.json')
net=copy.deepcopy(net0)
net.load['in_service']=False; net.sgen['in_service']=False; net.gen['in_service']=False
print('gen in_service unique', net.gen.in_service.unique(), 'bus', net.gen.bus.tolist())
pp.create_gen(net,1,p_mw=1.0,max_p_mw=1000,min_p_mw=-1000,vm_pu=1.0,name='ptdf_tmp')
print('gen after')
print(net.gen[['name','bus','in_service','vm_pu']])
print(net.ext_grid[['bus','in_service','vm_pu']])
try:
    pp.rundcpp(net,trafo_model='pi',check_connectivity=False,init='flat')
    print('ok')
except Exception as e:
    print('error', e)
