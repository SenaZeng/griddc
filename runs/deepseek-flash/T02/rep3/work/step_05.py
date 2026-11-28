import pandapower as pp, pandas as pd, numpy as np
net = pp.from_json('network.json')
print(pp.__version__)
# zero everything
net.load['p_mw']=0.0; net.gen['p_mw']=0.0; net.sgen['p_mw']=0.0; net.ext_grid['p_mw']=0.0
net.shunt['p_mw']=0.0
pp.rundcpp(net)
print(net.res_bus.p_mw.values)
print('line flows', net.res_line.p_from_mw.values)
print('trafo flows', net.res_trafo.p_hv_mw.values)
print('ext grid p', net.res_ext_grid.p_mw.values)