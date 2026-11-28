import pandapower as pp, numpy as np
net1 = pp.from_json('network.json')
net2 = pp.from_json('network.json')
pp.rundcpp(net1, trafo_model='t')
pp.rundcpp(net2, trafo_model='pi')
print('max line diff t vs pi', np.max(np.abs(net1.res_line.p_from_mw.values - net2.res_line.p_from_mw.values)))
print('max trafo diff', np.max(np.abs(net1.res_trafo.p_hv_mw.values - net2.res_trafo.p_hv_mw.values)))
print(net1.res_trafo.p_hv_mw.values)
print(net2.res_trafo.p_hv_mw.values)
