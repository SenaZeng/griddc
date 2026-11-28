import pandapower as pp
import pandas as pd
import numpy as np

net=pp.from_json('network.json')
gens=pd.read_csv('generators.csv')
limits=pd.read_csv('limits.csv')
lp=pd.read_csv('load_profile.csv')
print(gens.shape)
print(gens)
print('sum pmax', gens.p_max_mw.sum())
print('sum loads', net.load.p_mw.sum())
print('load profile sum', lp.h.sum()*net.load.p_mw.sum())
print('buses', net.bus.index.tolist())
print('branch count line', len(net.line), 'trafo', len(net.trafo))
# net load per bus aggregate
load_bus=net.load.groupby('bus')['p_mw'].sum()
print('load by bus')
print(load_bus)
print('total load', load_bus.sum())
# gens table bus pmax aggregate
gen_bus=gens.groupby('bus')['p_max_mw'].sum()
print('gen capacity by bus')
print(gen_bus)
print('total gen cap', gen_bus.sum())
print('all buses with gen or load')
print(set(load_bus.index)|set(gen_bus.index))
# net line trafo data
print(net.line[['from_bus','to_bus','length_km','r_ohm_per_km','x_ohm_per_km','c_nf_per_km','max_i_ka','parallel']].head())
print(net.trafo[['hv_bus','lv_bus','sn_mva','vk_percent','vkr_percent','pfe_kw','i0_percent','shift_degree','tap_side','tap_neutral','tap_min','tap_max','tap_pos']].head())
