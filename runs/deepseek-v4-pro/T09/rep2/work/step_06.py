import pandapower as pp, pandas as pd
net = pp.from_json('network.json')
pp.rundcpp(net)
print(net.res_line[['p_from_mw','p_to_mw','pl_mw']].head(10))
print(net.res_line[['p_from_mw','p_to_mw']].describe())
print(net.res_trafo[['p_hv_mw','p_lv_mw','pl_mw']].head())
print(net.res_ext_grid)
print(net.res_line.index)
