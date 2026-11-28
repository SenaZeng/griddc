import pandapower as pp
net = pp.from_json('network.json')
print('total load p', net.load.p_mw.sum())
print('loads buses', net.load.bus.tolist())
print('bus13 load', net.load[net.load.bus==13].p_mw.sum())
