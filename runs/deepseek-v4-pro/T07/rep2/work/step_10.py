import pandapower as pp
net = pp.from_json('network.json')
print('line in_service all', net.line.in_service.all())
print(net.line.in_service.value_counts())
print('trafo in_service all', net.trafo.in_service.all())
print(net.trafo.in_service.value_counts())
print('load in_service all', net.load.in_service.all())
print('gen/sgen in_service all?', net.gen.in_service.all(), net.sgen.in_service.all())
