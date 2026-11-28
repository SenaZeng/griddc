import pandapower as pp
from pandapower.pd2ppc import _pd2ppc
net=pp.from_json('network.json')
pp.rundcpp(net, init='flat')
ppc=_pd2ppc(net); ppci=ppc[0]
print(ppci['internal'].keys())
for k,v in ppci['internal'].items():
    print(k, v if not hasattr(v,'shape') else v.shape)
