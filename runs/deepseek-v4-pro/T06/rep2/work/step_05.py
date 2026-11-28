import pandapower as pp
net = pp.from_json('network.json')
print(net.ext_grid.columns.tolist())
print(net.ext_grid)
print(net.gen.columns.tolist())
print(net.sgen.columns.tolist())
print(net.load.columns.tolist())
