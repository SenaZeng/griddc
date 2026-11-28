import pandapower as pp, numpy as np, pandas as pd, copy
net = pp.from_json('network.json')
net.load['p_mw']=0.0; net.gen['p_mw']=0.0; net.sgen['p_mw']=0.0
pp.create_sgen(net, bus=3, p_mw=1.0)
pp.rundcpp(net)
print(net.res_line.columns.tolist())
print(net.res_trafo.columns.tolist())
print(net.res_line.head(3).to_string())
print(net.res_trafo.head(2).to_string())
print(net.res_bus.head(3))
