import pandapower as pp
import pandas as pd, numpy as np, json
net = pp.from_json('network.json')
gens = pd.read_csv('generators.csv')
tot = gens.p_max_mw.sum()
Lbg = net.load.p_mw.sum()
print('Lbg', Lbg)
print(net.trafo[['hv_bus','lv_bus','sn_mva','vk_percent','tap_pos','tap_neutral','tap_step_percent','shift_degree','tap_changer_type']].to_string())
print(net.ext_grid.to_string())
for _, r in gens.iterrows():
    p = r.p_max_mw * Lbg / tot
    gid = r.gen_id
    if gid.startswith('sgen'): net.sgen.at[int(gid.split('_')[1]), 'p_mw'] = p
    elif gid.startswith('ext'): net.ext_grid.at[int(gid.split('_')[2]), 'p_mw'] = p
    else: net.gen.at[int(gid.split('_')[1]), 'p_mw'] = p
pp.rundcpp(net)
print(net.res_line[['p_from_mw','p_to_mw']].to_string())
print(net.res_trafo[['p_hv_mw','p_lv_mw']].to_string())
print(net.res_ext_grid)