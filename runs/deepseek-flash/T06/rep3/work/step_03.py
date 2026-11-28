import pandapower as pp, pandas as pd, json
net = pp.from_json('network.json')
print(net)
for el in ['bus','line','trafo','gen','sgen','load','ext_grid','switch','shunt','trafo3w','impedance','dcline','ward','xward']:
    if el in net and len(net[el]):
        print('=====',el)
        print(net[el].to_string())
