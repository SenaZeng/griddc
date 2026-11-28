import pandapower as pp, json
net = pp.from_json('network.json')
print(net)
for el in ['bus','line','trafo','load','sgen','gen','ext_grid','storage','switch','shunt']:
    if hasattr(net, el) and len(getattr(net, el)):
        print('===',el)
        print(getattr(net,el).to_string())
