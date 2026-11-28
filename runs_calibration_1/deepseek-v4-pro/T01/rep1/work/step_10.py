import pandapower as pp
net = pp.from_json('network.json')
print(net.ext_grid)
print(net.gen)
print(net.sgen)
print(net.load)
print(net.trafo)
print(net.line[['from_bus','to_bus','length_km','r_ohm_per_km','x_ohm_per_km','c_nf_per_km','max_i_ka','in_service']].head())
