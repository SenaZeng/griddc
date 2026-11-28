import pandapower as pp
import pandas as pd, numpy as np

net = pp.from_json('network.json')
# run original dc
pp.rundcpp(net, trafo_model='pi', check_connectivity=False)
print('res_gen', net.res_gen[['p_mw']].to_string())
print('res_sgen', net.res_sgen[['p_mw']].to_string())
print('res_ext_grid', net.res_ext_grid[['p_mw']].to_string())
print('res_bus va_degree, p')
print(net.res_bus[['va_degree','p_mw']].to_string())
print('res_line p_from_mw')
print(net.res_line[['p_from_mw','p_to_mw','loading_percent']].head())
print('res_trafo p_hv_mw')
print(net.res_trafo[['p_hv_mw','p_lv_mw','loading_percent']].head())
# total load
print('total load', net.load.p_mw.sum())
print('total gen max?')
