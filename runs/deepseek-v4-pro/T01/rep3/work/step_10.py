import pandapower as pp
net=pp.from_json('network.json')
print(net.load[['bus','p_mw','scaling','in_service']])
print('sum p', net.load.p_mw.sum(), 'sum effective', (net.load.p_mw*net.load.scaling*net.load.in_service).sum())
print('bus 8 load', net.load[net.load.bus==8])
print('any scaling !=1', (net.load.scaling!=1).sum(), 'any in_service false', (~net.load.in_service).sum())
