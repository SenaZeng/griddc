import pandapower as pp
import pandas as pd
import numpy as np

net=pp.from_json('network.json')
gens=pd.read_csv('generators.csv')
loads=net.load.copy()
print('loads sum', net.load.p_mw.sum())
print('gens max sum', gens.p_max_mw.sum())
print('buses with load:', net.load.bus.tolist(), 'load values:', net.load.p_mw.tolist())
print('gens bus counts')
print(gens.groupby('bus').agg(n=('gen_id','count'), max=('p_max_mw','sum')))
print('net.bus index', net.bus.index.tolist())
print('net.gen', net.gen[['bus','p_mw']].to_string())
print('net.sgen', net.sgen[['bus','p_mw']].to_string())
print('net.ext_grid', net.ext_grid[['bus','min_p_mw','max_p_mw']].to_string())
# Check if all generator buses exist
print('missing buses?', set(gens.bus)-set(net.bus.index))
