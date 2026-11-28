import pandapower as pp, numpy as np, pandas as pd
net = pp.from_json('network.json')
pp.rundcpp(net)
ppc = net._ppc
print(ppc['branch'].shape, ppc['bus'].shape)
print(ppc['branch'][:3])
print(ppc['bus'][:3])
print(np.allclose(ppc['bus'][:,0], net.bus.index.values))
print('flows', net.res_line.p_from_mw.values[:5], net.res_trafo.p_hv_mw.values)
print('gen', net.res_gen.p_mw.values, net.res_sgen.p_mw.values, net.res_ext_grid.p_mw.values)
