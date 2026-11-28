import pandapower as pp, json
net = pp.from_json('network.json')
print(net)
pp.runpp(net)
print(net.res_bus)