import pandapower as pp, pandas as pd, numpy as np, warnings
warnings.filterwarnings('ignore')

net = pp.from_json('network.json')
orig_load = net.load.p_mw.copy()
Pmax_total = 3405.0
# add sgen for ext_grid share if not exists
if not ((net.sgen.bus==12) & (net.sgen.name=='ext_grid_share')).any():
    pp.create_sgen(net, 12, p_mw=0, name='ext_grid_share', max_p_mw=197, min_p_mw=0, controllable=False)
else:
    net.sgen.loc[(net.sgen.bus==12)&(net.sgen.name=='ext_grid_share'), 'p_mw']=0

def run_case(h, D):
    net.load.p_mw = orig_load * h
    # data center at bus 6
    net.load.loc[net.load.bus==6, 'p_mw'] += D  # assume load at bus6 exists
    total_load = orig_load.sum()*h + D
    alpha = total_load / Pmax_total
    net.gen.p_mw = net.gen.max_p_mw.values * alpha
    net.sgen.p_mw = net.sgen.max_p_mw.values * alpha
    # ext_grid_share
    net.sgen.loc[(net.sgen.bus==12)&(net.sgen.name=='ext_grid_share'), 'p_mw'] = 197.0 * alpha
    # set ext_grid? none
    pp.rundcpp(net, check_connectivity=False)
    return net.res_bus, net.res_line, net.res_trafo

bus, line, trafo = run_case(1.0, 0.0)
print('slack p_mw', net.res_ext_grid)
print('line flows head', line.p_from_mw.head())
print('line loading max', line.loading_percent.max())
print('trafo flows', trafo.p_hv_mw)
print('trafo loading max', trafo.loading_percent.max())
print('sum gen', net.res_gen.p_mw.sum(), 'sum sgen', net.res_sgen.p_mw.sum(), 'sum load', net.res_load.p_mw.sum())
