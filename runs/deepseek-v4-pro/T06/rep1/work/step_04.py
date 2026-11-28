import pandapower as pp, pandas as pd, numpy as np, json, warnings
warnings.filterwarnings('ignore')

net0 = pp.from_json('network.json')
# copy of original load values
load_bg = net0.load['p_mw'].copy()
P_bg = load_bg.sum()
print('P_bg', P_bg)
print('gen file max sum', pd.read_csv('generators.csv')['p_max_mw'].sum())

gen_df = pd.read_csv('generators.csv')
print(gen_df.groupby('bus')['p_max_mw'].sum())

def build(Pdc):
    net = pp.from_json('network.json')
    total_load = P_bg + Pdc
    factor = total_load / 3405.0
    # set gen and sgen p_mw
    net.gen['p_mw'] = net.gen['max_p_mw'] * factor
    net.sgen['p_mw'] = net.sgen['max_p_mw'] * factor
    # add ext_grid_0 as sgen at bus 12
    pp.create_sgen(net, 12, p_mw=197.0*factor, max_p_mw=197.0, name='ext_grid_0_as_sgen')
    # add data center load at bus 13
    pp.create_load(net, 13, p_mw=Pdc, name='data_center')
    return net

net = build(0.0)
pp.rundcpp(net, calculate_voltage_angles=True)
print('res_ext_grid', net.res_ext_grid)
print('va nan?', net.res_bus.va_degree.isna().any())
print('res_line p_from head')
print(net.res_line[['p_from_mw','p_to_mw']].head())
print('res_trafo')
print(net.res_trafo[['p_hv_mw','p_lv_mw']])
print('load sum', net.load.p_mw.sum())
print('gen sum', net.gen.p_mw.sum() + net.sgen.p_mw.sum())
print('diff', net.gen.p_mw.sum() + net.sgen.p_mw.sum() - net.load.p_mw.sum())
