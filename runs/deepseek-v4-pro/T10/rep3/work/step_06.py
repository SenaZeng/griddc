import pandapower as pp
import numpy as np
import pandas as pd

net = pp.from_json('network.json')
gens = pd.read_csv('generators.csv')

# Remove original gen/sgen; keep loads and ext_grid
net.gen.drop(net.gen.index, inplace=True)
net.sgen.drop(net.sgen.index, inplace=True)

# Add generators from CSV
for _, row in gens.iterrows():
    pp.create_gen(net, bus=int(row.bus), p_mw=0.0, name=str(row.gen_id), max_p_mw=float(row.p_max_mw), min_p_mw=0.0)

# Total load
L0 = net.load.p_mw.sum()
S = gens.p_max_mw.sum()
print('L0', L0, 'S', S)
# Set generation at h=1 P=0
alpha = L0/S
for i, row in gens.iterrows():
    gen_idx = net.gen[net.gen.name==str(row.gen_id)].index[0]
    net.gen.at[gen_idx,'p_mw'] = float(row.p_max_mw)*alpha

# net.load p_mw at h=1 already.
pp.rundcpp(net, trafo_model='pi', calculate_voltage_angles=True, init='flat')
print('ext_grid res', net.res_ext_grid)
print('total gen', net.res_gen.p_mw.sum())
print('total load', net.load.p_mw.sum())
print('flow first lines')
print(net.res_line[['p_from_mw','p_to_mw','loading_percent']].head())
print(net.res_trafo[['p_hv_mw','p_lv_mw','loading_percent']].head())
