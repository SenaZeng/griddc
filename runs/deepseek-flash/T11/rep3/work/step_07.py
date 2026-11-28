import pandapower as pp, numpy as np, time
net = pp.from_json('network.json')
t0=time.time(); pp.rundcpp(net); print('run1', time.time()-t0)
t0=time.time(); pp.rundcpp(net); print('run2', time.time()-t0)
t0=time.time(); pp.rundcpp(net); print('run3', time.time()-t0)
print(type(net._ppc), list(net._ppc.keys())[:10])
ppc = net._ppc['ppc']
print(ppc['bus'].shape, ppc['branch'].shape, ppc['baseMVA'])
print('ref', ppc['bus'][:,1])
