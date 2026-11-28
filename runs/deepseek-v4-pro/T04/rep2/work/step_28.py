import pandapower as pp, numpy as np, pandas as pd
net=pp.from_json('network.json')
print(net.shunt)
print(net.shunt[['bus','p_mw','q_mvar','in_service']])
# Does DC include shunt? Run base original and compare bus p_mw sum
pp.rundcpp(net, check_connectivity=False)
print('res_bus p sum', net.res_bus.p_mw.sum())
print('load sum', net.load.p_mw.sum())
print('gen sum', net.gen.p_mw.sum())
print('sgen sum', net.sgen.p_mw.sum())
print('ext', net.res_ext_grid.p_mw.sum())
# net bus p = gen+sgen+ext - load? no shunt?
print('gen+sgen+ext-load sum', net.gen.p_mw.sum()+net.sgen.p_mw.sum()+net.res_ext_grid.p_mw.sum()-net.load.p_mw.sum())
