import pandas as pd, numpy as np
gen=pd.read_csv('generators.csv')
loads=pd.read_csv('load_profile.csv')
print(gen.p_max_mw.sum())
print(gen.groupby('bus').p_max_mw.sum())
import pandapower as pp
net=pp.from_json('network.json')
print('load sum MW', net.load.p_mw.sum())
print('load buses')
print(net.load[['bus','p_mw']])
print('max h', loads.h.max())
print('peak background', net.load.p_mw.sum()*loads.h.max())
