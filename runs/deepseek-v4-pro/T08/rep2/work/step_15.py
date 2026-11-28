import pandapower as pp
net = pp.from_json('network.json')
print(net.load.scaling.unique())
print(net.sgen.scaling.unique())
print(net.gen.scaling.unique())
print(net.line.df.shape, net.trafo.df.shape)
print(net.line.in_service.unique(), net.trafo.in_service.unique())
print(net.gen.in_service.unique(), net.sgen.in_service.unique())
print(net.load.in_service.unique())
