import pandapower as pp
net=pp.from_json('network.json')
print(net)
print(net.bus.head(20))
print(net.load.to_string())
print(net.sgen.to_string())
print(net.gen.to_string())
print(net.line[['from_bus','to_bus','length_km','x_ohm_per_km','r_ohm_per_km','parallel','in_service']].to_string())
print(net.trafo.to_string())
