import pandapower as pp
import pandas as pd, numpy as np
net = pp.from_json('network.json')
net.gen['min_p_mw']=0.0
net.sgen['min_p_mw']=0.0
net.ext_grid['min_p_mw']=-1e9
net.ext_grid['max_p_mw']=1e9
Bg=net.load.p_mw.sum()
Ptot=3405.0
gen_pmax=net.gen.max_p_mw.values.astype(float)
sgen_pmax=net.sgen.max_p_mw.values.astype(float)
s=Bg/Ptot
net.gen.p_mw=gen_pmax*s
net.sgen.p_mw=sgen_pmax*s
pp.rundcpp(net, trafo_model='pi', calculate_voltage_angles=True)
print(net.res_trafo.columns.tolist())
print(net.res_trafo.head())
print(net.res_line.columns.tolist())
print(net.res_ext_grid.columns.tolist())
print(net.res_ext_grid)
