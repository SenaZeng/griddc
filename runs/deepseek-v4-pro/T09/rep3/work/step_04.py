import pandapower as pp
net=pp.from_json('network.json')
print('net.gen')
print(net.gen[['name','bus','p_mw','min_p_mw','max_p_mw']])
print('net.sgen')
print(net.sgen[['name','bus','p_mw','min_p_mw','max_p_mw']])
print('net.ext_grid')
print(net.ext_grid[['name','bus','vm_pu','va_degree','slack_weight']])
print(net.load[['name','bus','p_mw']])
