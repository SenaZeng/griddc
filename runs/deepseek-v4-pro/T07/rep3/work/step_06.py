import pandapower as pp, numpy as np, pandas as pd
net = pp.from_json('network.json')
try:
    pp.rundcpp(net)
    print('ok default')
    print(net.res_line[['p_from_mw','p_to_mw']].head(5))
    print(net.res_trafo[['p_hv_mw','p_lv_mw']].head())
except Exception as e:
    print('ERR', type(e), e)
    import traceback; traceback.print_exc()
