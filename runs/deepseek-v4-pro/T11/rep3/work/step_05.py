import pandas as pd, json
gen = pd.read_csv('generators.csv')
lim = pd.read_csv('limits.csv')
load = pd.read_csv('load_profile.csv')
print(gen.head())
print('total pmax', gen.p_max_mw.sum())
print('counts', gen.shape)
print('buses counts', gen.groupby('bus').agg(n=('gen_id','count'), pmax=('p_max_mw','sum')))
import pandapower as pp
net=pp.from_json('network.json')
print('net load total', net.load.p_mw.sum())
print('gen pmax by bus net', net.gen.groupby('bus').max_p_mw.sum(), net.sgen.groupby('bus').max_p_mw.sum(), net.ext_grid.max_p_mw.sum())
print('load_profile rows', len(load), 'h range', load.h.min(), load.h.max())
print(load.tail(20))
