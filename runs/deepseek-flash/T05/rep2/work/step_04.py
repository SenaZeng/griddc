import pandapower as pp, pandas as pd
net = pp.from_json('network.json')
for k in ['bus','load','sgen','gen','ext_grid','line','trafo']:
    print('===',k)
    print(getattr(net,k).to_string())
