import pandapower as pp, numpy as np, pandas as pd
net=pp.from_json('network.json')
print(net.sn_mva, net.bus.vn_kv.unique())
pp.rundcpp(net)
print(np.round(net.res_line.p_from_mw.values,2))
print(np.round(net.res_trafo.p_hv_mw.values,2))
print(net.res_ext_grid)
