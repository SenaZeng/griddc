import pandapower as pp
import numpy as np
import pandas as pd

net = pp.from_json('network.json')
gens = pd.read_csv('generators.csv')
net.gen.drop(net.gen.index, inplace=True)
net.sgen.drop(net.sgen.index, inplace=True)
for _, row in gens.iterrows():
    pp.create_sgen(net, bus=int(row.bus), p_mw=0.0, name=str(row.gen_id), max_p_mw=float(row.p_max_mw), min_p_mw=0.0)

L0 = net.load.p_mw.sum()
S = gens.p_max_mw.sum()
alpha = L0/S
for i, row in gens.iterrows():
    idx = net.sgen[net.sgen.name==str(row.gen_id)].index[0]
    net.sgen.at[idx,'p_mw'] = float(row.p_max_mw)*alpha

pp.rundcpp(net, trafo_model='pi', calculate_voltage_angles=True, init='flat')
print('ext_grid res', net.res_ext_grid[['p_mw']].to_string())
print('total sgen', net.res_sgen.p_mw.sum())
print('total load', net.load.p_mw.sum())
print('flow first lines')
print(net.res_line[['p_from_mw','p_to_mw','loading_percent']].head(15).to_string())
print(net.res_trafo[['p_hv_mw','p_lv_mw','loading_percent']].head().to_string())
