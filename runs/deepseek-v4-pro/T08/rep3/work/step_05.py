import pandapower as pp, numpy as np, pandas as pd
net = pp.from_json('network.json')
ppc = pp.converter.to_ppc(net, calculate_voltage_angles=False, init='flat')
print(type(ppc))
print(ppc.keys())
print('baseMVA', ppc['baseMVA'])
print('bus shape', ppc['bus'].shape)
print('branch shape', ppc['branch'].shape)
print('bus columns')
print(ppc['bus'][:5])
print('branch first')
print(ppc['branch'][:5])
# internal lookups
net._pd2ppc_lookups
print(net._pd2ppc_lookups.keys())
for k,v in net._pd2ppc_lookups.items():
    print(k, type(v), v if not hasattr(v,'shape') else v.shape)
    if hasattr(v,'shape') and v.shape[0]<100:
        print(v)
