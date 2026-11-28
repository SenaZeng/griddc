import pandapower as pp, numpy as np, pandas as pd
net = pp.from_json('network.json')
print(net)
for el in ['bus','load','gen','sgen','ext_grid','line','trafo','storage','shunt','asymmetric_load','ward','xward','dcline']:
    if el in net and len(net[el])>0:
        print('===',el)
        print(net[el].to_string())
