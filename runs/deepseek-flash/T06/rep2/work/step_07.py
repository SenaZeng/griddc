code='''
import pandapower as pp, pandas as pd, numpy as np, json, networkx as nx
net = pp.from_json('network.json')
gen_df = pd.read_csv('generators.csv')
lim = pd.read_csv('limits.csv')
print(gen_df.groupby(gen_df.gen_id.str.split('_').str[0]).p_max_mw.sum())
print('Pmax total', gen_df.p_max_mw.sum())
print('bg load', net.load.p_mw.sum())
print(net.shunt)
print(net.ext_grid.to_string())
'''
open('step_a.py','w').write(code)
exec(compile(code,'s','exec'))
