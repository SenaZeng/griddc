import numpy as np, pandas as pd, pandapower as pp
net=pp.from_json('network.json'); pp.rundcpp(net)
ppci=net['_ppc']['internal']; br=ppci['branch']
print(br[30:,:])
print(ppci['bus'][:, [0,1,9,11]])
print(net.trafo[['hv_bus','lv_bus']])
print(net['_ppc']['internal']['branch_is'] if 'branch_is' in ppci else '')
print(ppci['Cft'].shape, ppci['Cft'].toarray()[33:].nonzero())
