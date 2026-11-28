import pandapower as pp, numpy as np, pandas as pd
pd.set_option('display.width',250); pd.set_option('display.max_columns',60)
net=pp.from_json('network.json'); pp.rundcpp(net)
ppci=net['_ppc']['internal']
print(ppci.keys())
b=ppci['branch']; print(b.shape); print(b[:,:13])
print(ppci['bus'][:, [0,1,9,10,11,12]])
print(ppci.get('internal',{}).keys() if 'internal' in ppci else '')