import pandapower as pp, pandas as pd, numpy as np, warnings
warnings.filterwarnings('ignore')
net = pp.from_json('network.json')
print('pandapower', pp.__version__)
print('signature rundcpp:', pp.rundcpp.__doc__[:500])
try:
    pp.rundcpp(net)
    print('success')
    print(net.res_gen[['p_mw']])
    print(net.res_sgen[['p_mw']])
    print(net.res_ext_grid[['p_mw']])
    print(net.res_bus[['p_mw']])
    print(net.res_line[['p_from_mw','p_to_mw']].head())
    print(net.res_trafo[['p_hv_mw','p_lv_mw']].head())
except Exception as e:
    import traceback; traceback.print_exc()
