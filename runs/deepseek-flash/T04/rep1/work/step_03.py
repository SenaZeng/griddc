import pandapower as pp, pandapower.networks as pn
net = pp.from_json('network.json')
print(net)
pp.runpp(net)
print(net.res_bus)
