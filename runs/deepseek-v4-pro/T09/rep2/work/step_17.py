import pandapower as pp
net=pp.from_json('network.json')
for tab in ['switch','bus','line','trafo','load','sgen','gen','ext_grid','shunt']:
    if hasattr(net, tab):
        print(tab, getattr(net, tab).shape)
print('switches' if hasattr(net,'switch') else 'no switch')
if hasattr(net,'switch'):
    print(net.switch)
