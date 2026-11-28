import pandapower as pp
import pandas as pd
import numpy as np
net = pp.from_json('network.json')
print('net keys', list(net.keys()))
for comp in ['bus','line','trafo','load','sgen','gen','ext_grid']:
    if comp in net and hasattr(net[comp], 'shape'):
        print('\n---', comp, '---')
        print(net[comp].to_string())
    elif comp in net:
        print(comp, net[comp])
