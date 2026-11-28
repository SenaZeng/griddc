import pandapower as pp, pandas as pd
pd.set_option('display.width',250)
net=pp.from_json('network.json')
for t in ['bus','load','sgen','gen','ext_grid','shunt','line','trafo']:
    print('=====',t)
    print(getattr(net,t).to_string())
