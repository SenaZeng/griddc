import pandapower as pp
net=pp.from_json('network.json')
print(net.line['in_service'].all(), net.trafo['in_service'].all(), net.bus['in_service'].all())
print(net.line.index.tolist())
