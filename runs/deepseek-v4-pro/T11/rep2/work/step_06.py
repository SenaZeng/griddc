import pandapower as pp, pandas as pd, numpy as np, networkx as nx, json, warnings
warnings.filterwarnings('ignore')
net = pp.from_json('network.json')
gens=pd.read_csv('generators.csv')
base_total = net.load.p_mw.sum()
total_max = gens.p_max_mw.sum()
print('total max from csv', total_max)
print('sum net gen max', net.gen.max_p_mw.sum(), 'sgen max', net.sgen.max_p_mw.sum(), 'ext', net.ext_grid.max_p_mw.sum())

def set_dispatch(net, h, q):
    S = h*base_total + q
    alpha = S/total_max
    net.gen.p_mw = net.gen.max_p_mw * alpha
    net.sgen.p_mw = net.sgen.max_p_mw * alpha
    # loads: base load * h, plus q at bus6
    net.load['p_mw'] = net.load['p_mw_base'] if False else None
    # Need original base loads; we can restore from dict or store before modifying.
    return net

# We need keep base load values. Let's use local.
base_loads = net.load.p_mw.copy()
base_by_bus_load = net.load.groupby('bus')['p_mw'].sum().to_dict()
def set_case(net, h, q, base_load_series):
    S = h*base_total + q
    alpha = S/total_max
    net.gen.p_mw = net.gen.max_p_mw * alpha
    net.sgen.p_mw = net.sgen.max_p_mw * alpha
    # loads: each load scaled by h, and add q to loads at bus 6 (maybe multiple loads at bus? one load)
    net.load.p_mw = base_load_series * h
    # add q to bus6: if multiple loads at bus6? group sum, but load table one per bus? We'll distribute to first load bus6.
    mask = net.load.bus == 6
    if mask.any():
        # split q equally among loads at bus6 (only one)
        net.load.loc[mask, 'p_mw'] += q / mask.sum()
    return net

set_case(net, 1.0, 0.0, base_loads)
pp.rundcpp(net, trafo_model='pi', calculate_voltage_angles=True)
print('base q0 ext_grid p', net.res_ext_grid.p_mw.values)
print('res line head')
print(net.res_line[['p_from_mw','p_to_mw']].head())
print('res trafo head')
print(net.res_trafo[['p_hv_mw','p_lv_mw']].head())
print('max line flow', np.abs(net.res_line.p_from_mw).max())
print('max trafo flow', np.abs(net.res_trafo.p_hv_mw).max())
