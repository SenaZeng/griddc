import pandapower as pp, numpy as np
net = pp.from_json('network.json')
# set all gen/sgen/ext_grid p to something? Actually run default first
pp.rundcpp(net, check_connectivity=True)
ppc = net._ppc
print(type(ppc), ppc.keys())
for k,v in ppc.items():
    if isinstance(v, dict):
        print(k, v.keys())
    else:
        try: print(k, type(v), getattr(v,'shape',None))
        except: print(k, type(v))
# Bbus, Bf
print('Bbus shape', ppc['internal']['Bbus'].shape)
print('Bf shape', ppc['internal']['Bf'].shape)
print('Bbus dense')
print(ppc['internal']['Bbus'].toarray()[:6,:6])
print('Bf dense first')
print(ppc['internal']['Bf'].toarray()[:5,:10])
