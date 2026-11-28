import pandapower as pp
net = pp.from_json('network.json')
print(net)
for el in ['bus','load','sgen','gen','ext_grid','line','trafo']:
    print('=====',el)
    print(getattr(net,el).head(30).to_string())
print('bus vn', net.bus[['name','vn_kv']].to_string())
print(net.line[['from_bus','to_bus','x','r','length_km','name']].to_string())
print(net.trafo.to_string())