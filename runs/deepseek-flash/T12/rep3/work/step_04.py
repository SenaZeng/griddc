import pandapower as pp
net=pp.from_json('network.json')
print(net)
for name in ['bus','load','gen','sgen','ext_grid','line','trafo','switch','shunt']:
    try:
        obj=getattr(net,name)
        print('===',name, len(obj)); print(obj)
    except Exception as e: print(name,e)
