import pandapower as pp, pandas as pd, numpy as np, json

net = pp.from_json('network.json')
gens_df = pd.read_csv('generators.csv')
limits_df = pd.read_csv('limits.csv')
load_profile = pd.read_csv('load_profile.csv')

print('gens_df', gens_df.shape)
print(gens_df.head())
print(gens_df.tail())
print('Pmax total from csv', gens_df.p_max_mw.sum())
print('load sum', net.load.p_mw.sum())
print('net gen max', net.gen.max_p_mw.sum(), 'sgen max', net.sgen.max_p_mw.sum(), 'ext max', net.ext_grid.max_p_mw.sum())
# Ensure mapping p_max matches net gen/sgen max for gen/sgen rows
print('gen max compare', (gens_df[gens_df.gen_id.str.startswith('gen_')].p_max_mw.values == net.gen.max_p_mw.values).all())
print('sgen max compare', (gens_df[gens_df.gen_id.str.startswith('sgen_')].p_max_mw.values == net.sgen.max_p_mw.values).all())
