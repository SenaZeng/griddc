import pandapower as pp, numpy as np, pandas as pd
net = pp.from_json('network.json')
pp.rundcpp(net, trafo_model='pi', check_connectivity=False, switch_rx_ratio=2)
print(net.res_line[['p_from_mw','p_to_mw']].head(10))
print('sum p_from_mw', net.res_line.p_from_mw.sum(), 'sum p_to_mw', net.res_line.p_to_mw.sum())
print(net.res_trafo[['p_hv_mw','p_lv_mw']])
print('ext_grid', net.res_ext_grid[['p_mw']])
print('load sum', net.load.p_mw.sum(), 'gen+sgen sum', net.gen.p_mw.sum()+net.sgen.p_mw.sum())
print('res gen/sgen?')
