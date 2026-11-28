import pandapower as pp
net=pp.from_json('network.json')
print(net)
for el in ['bus','line','trafo','load','gen','sgen','ext_grid']:
    try:
        print(el, net[el].shape)
    except Exception as e: print(el,e)
print(net.bus)
print(net.load)
print(net.line[['from_bus','to_bus','max_i_ka','length_km','in_service']])
print(net.trafo[['hv_bus','lv_bus','sn_mva','in_service']])
print(net.gen)
