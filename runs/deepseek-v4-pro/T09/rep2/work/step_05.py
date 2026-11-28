import pandapower as pp, pandas as pd, numpy as np
net = pp.from_json('network.json')
pp.rundcpp(net, trafo_model='pi', calculate_voltage_angles=True)
print(net.res_line.columns.tolist())
print(net.res_trafo.columns.tolist())
print(net.res_ext_grid)
print(net.res_line[['from_bus','to_bus','p_from_mw','p_to_mw','pl_mw']].head(10))
print(net.res_trafo[['hv_bus','lv_bus','p_hv_mw','p_lv_mw','pl_mw']].head())
