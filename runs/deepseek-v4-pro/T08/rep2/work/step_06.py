import pandapower as pp
net = pp.from_json('network.json')
print(net.sgen[['name','bus','p_mw','max_p_mw','min_p_mw','controllable']])
print(net.gen[['name','bus','p_mw','max_p_mw','min_p_mw','controllable']])
print(net.ext_grid[['name','bus','max_p_mw','min_p_mw']])
