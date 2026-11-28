import pandas as pd
g = pd.read_csv('generators.csv')
print(g.to_string())
print(g.columns)
print('total max', g.max_mw.sum())
print('num', len(g))
l=pd.read_csv('limits.csv')
print(l.tail(10).to_string())
# net loads total
import pandapower as pp
net=pp.from_json('network.json')
print('net load total MW', net.load.p_mw.sum())
print('net gen total max?', net.gen.max_p_mw.sum() if 'max_p_mw' in net.gen else net.gen[['p_mw']].sum())
print('net sgen max?', net.sgen.max_p_mw.sum() if 'max_p_mw' in net.sgen else net.sgen[['p_mw']].sum())
print('ext_grid', net.ext_grid)
