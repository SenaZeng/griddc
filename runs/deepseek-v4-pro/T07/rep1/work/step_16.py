import pandapower as pp
net=pp.from_json('network.json')
print(net.line.in_service.value_counts())
print(net.trafo.in_service.value_counts())
print(net.gen.in_service.value_counts())
print(net.sgen.in_service.value_counts())
print(net.load.in_service.value_counts())
