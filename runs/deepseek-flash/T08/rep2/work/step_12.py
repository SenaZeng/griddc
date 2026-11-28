import pandapower as pp, numpy as np
net = pp.from_json('network.json')
print(net.sgen.dtypes)
print(net.sgen.iloc[0].to_dict())
print(net.load.dtypes)
