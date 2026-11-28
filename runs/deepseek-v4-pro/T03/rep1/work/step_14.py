import pandapower as pp
net=pp.from_json('network.json')
print('line in_service all', net.line.in_service.all(), 'trafo in_service all', net.trafo.in_service.all())
print(net.line.in_service.value_counts())
print(net.trafo.in_service.value_counts())
