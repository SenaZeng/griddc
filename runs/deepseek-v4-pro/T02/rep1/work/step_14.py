import pandapower as pp, pandas as pd
net=pp.from_json('network.json')
print(net.line.in_service.value_counts().to_dict())
print(net.trafo.in_service.value_counts().to_dict())
print(net.gen.in_service.value_counts().to_dict())
print(net.sgen.in_service.value_counts().to_dict())
print(net.load.in_service.value_counts().to_dict())
print(net.bus.in_service.value_counts().to_dict())
