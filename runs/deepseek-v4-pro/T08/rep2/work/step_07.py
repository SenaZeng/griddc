import pandapower as pp
import pandas as pd, numpy as np
net = pp.from_json('network.json')
gens = pd.read_csv('generators.csv')
# Map gen_id to element types
# net.gen indices 0..9, net.sgen 0..21, ext_grid 0
S = gens.p_max_mw.sum()
print('S', S)
gbus = gens.groupby('bus').p_max_mw.sum()
print(gbus)
# loads base
loads = net.load.groupby('bus').p_mw.sum()
print('load sum', loads.sum())
# background base total B
B = loads.sum()
print('B', B)
# background flow with h=1 and generation proportional to all gens including ext_grid
# Let's setup net: use ext_grid as one of generators? We'll add sgen at bus 12 for ext_grid share and set original gens/sgens.
net2 = pp.from_json('network.json')
# set all gen p_mw
for idx, row in net2.gen.iterrows():
    # find gens csv gen_id = gen_{idx}
    p = gens.loc[gens.gen_id==f'gen_{idx}', 'p_max_mw'].iloc[0]
    net2.gen.at[idx,'p_mw'] = p/S * B
    net2.gen.at[idx,'controllable'] = False
for idx, row in net2.sgen.iterrows():
    p = gens.loc[gens.gen_id==f'sgen_{idx}', 'p_max_mw'].iloc[0]
    net2.sgen.at[idx,'p_mw'] = p/S * B
    net2.sgen.at[idx,'controllable'] = False
# add ext_grid share as sgen at bus 12
import pandapower as pp
pp.create_sgen(net2, 12, p_mw=197.0/S*B, q_mvar=0, name='ext_grid_share')
# set loads background
for idx, row in net2.load.iterrows():
    net2.load.at[idx,'p_mw'] = net2.load.at[idx,'p_mw']  # already base
# Run DC
pp.rundcpp(net2, trafo_model='pi', init='flat')
print('ext_grid res', net2.res_ext_grid)
print('gen total scheduled', net2.gen.p_mw.sum()+net2.sgen.p_mw.sum())
print('load total', net2.load.p_mw.sum())
print('line p_from_mw first')
print(net2.res_line[['p_from_mw','p_to_mw']].head())
print('trafo p_hv_mw')
print(net2.res_trafo[['p_hv_mw','p_lv_mw']].head())
