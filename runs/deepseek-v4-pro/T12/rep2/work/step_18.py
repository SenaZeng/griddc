import pandapower as pp
net=pp.from_json('network.json')
print('lines in_service all', net.line.in_service.all(), 'count', len(net.line))
print('trafos in_service all', net.trafo.in_service.all(), 'count', len(net.trafo))
print('load in_service all', net.load.in_service.all())
print('gen in_service all', net.gen.in_service.all())
print('sgen in_service all', net.sgen.in_service.all())