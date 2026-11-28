import pandapower as pp
import pandas as pd
net=pp.from_json('network.json')
# set all loads/gens/sgens/ext_grid to zero? first run original to inspect
try:
    pp.rundcpp(net, check_connectivity=False)
    print('ok')
    print(net.res_line[['from_bus','to_bus','p_from_mw','p_to_mw','loading_percent']].head())
    print(net.res_trafo[['hv_bus','lv_bus','p_hv_mw','p_lv_mw','loading_percent']].head())
    print(net.res_ext_grid)
    print('total gen p', net.gen.p_mw.sum()+net.sgen.p_mw.sum()+net.ext_grid.p_mw.sum() if False else '')
    print(net.res_bus[['p_mw']])
except Exception as e:
    print('ERR', type(e), e)