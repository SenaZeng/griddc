import pandapower as pp
net=pp.from_json('network.json')
print(net.load['in_service'].unique())
print(net.gen['in_service'].unique())
print(net.sgen['in_service'].unique())
print(net.line['in_service'].unique())
print(net.trafo['in_service'].unique())
