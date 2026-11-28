import pandapower as pp
net = pp.from_json('network.json')
print(net)
print(net.bus)
print(net.load)
print(net.line)
print(net.trafo)
print(net.gen)
print(net.ext_grid)
