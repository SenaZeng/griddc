import pandapower as pp, pandas as pd
pd.set_option('display.width',200)
net = pp.from_json('network.json')
for t in ['bus','load','sgen','gen','ext_grid','shunt']:
    print('=====',t)
    print(getattr(net,t))
print('===== line')
print(net.line[['from_bus','to_bus','in_service','length_km']].head())
print(net.trafo)
