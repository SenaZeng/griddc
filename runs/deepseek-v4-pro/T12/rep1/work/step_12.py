import pandapower as pp
net0=pp.from_json('network.json')
print(net0.line.df.unique() if 'df' in net0.line else 'no')
print(net0.line.in_service.unique())
print(net0.trafo.df.unique() if 'df' in net0.trafo else 'no')
print(net0.trafo.in_service.unique())
print(net0.line[['from_bus','to_bus']].head(10))
print(net0.line[['from_bus','to_bus']].tail(10))
