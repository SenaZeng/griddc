import pandapower as pp
net=pp.from_json('network.json')
print('line in_service false count', (~net.line.in_service).sum())
print('trafo in_service false count', (~net.trafo.in_service).sum())
print('line indices', net.line.index.tolist())
print('trafo indices', net.trafo.index.tolist())
