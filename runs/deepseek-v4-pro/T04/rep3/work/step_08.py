import pandapower as pp
net = pp.from_json('network.json')
print(net.gen[['bus','vm_pu','p_mw']])
print(net.sgen[['bus','p_mw']])
print(net.ext_grid[['bus','vm_pu']])
