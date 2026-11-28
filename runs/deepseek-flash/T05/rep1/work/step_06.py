import pandapower as pp
net = pp.from_json('network.json')
print(list(net.trafo.columns))
print(net.trafo)
print(net.line.iloc[0])
