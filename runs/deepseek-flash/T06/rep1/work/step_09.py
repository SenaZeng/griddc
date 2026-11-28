import pandapower as pp, pandas as pd, numpy as np
net=pp.from_json('network.json')
pp.rundcpp(net)
print(net.res_line.columns.tolist())
print(net.res_line[['p_from_mw','p_to_mw','q_from_mvar','q_to_mvar']].head())
print(net.res_trafo.columns.tolist())
print(net.res_trafo[['p_hv_mw','p_lv_mw']])
print(net.res_ext_grid)
print(net.res_gen[['p_mw']].sum(), net.res_sgen[['p_mw']].sum(), net.res_load[['p_mw']].sum())
