import pandapower as pp, numpy as np
net = pp.from_json('network.json')
print(net)
import pandas as pd
pd.set_option('display.width',200)
for el in ['bus','load','gen','sgen','ext_grid','line','trafo','storage','switch','shunt','dcline','ward','xward','impedance','tcsc']:
    if hasattr(net,el) and len(getattr(net,el)):
        print('---',el)
        print(getattr(net,el).to_string())
