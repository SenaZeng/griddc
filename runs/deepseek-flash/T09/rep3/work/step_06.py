import pandapower as pp, numpy as np, pandas as pd
net=pp.from_json('network.json')
pp.runpp(net)
print(net._ppc.keys())
print(net._ppc['branch'])
print(net._ppc['bus'][:, [0,1,2,3,4,5,6,7,8,9,10]])
