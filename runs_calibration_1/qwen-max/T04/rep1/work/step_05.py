import pandapower as pp
net = pp.from_json('network.json')
print(net.trafo.columns.tolist())
print(net.trafo.to_string())
print(net.ext_grid[['bus','vm_pu','va_degree']].to_string())
print(net.shunt.to_string())