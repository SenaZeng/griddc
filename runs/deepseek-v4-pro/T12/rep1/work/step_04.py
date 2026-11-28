import pandas as pd, pandapower as pp
gens=pd.read_csv('generators.csv')
print(gens)
print('bus range net', pp.from_json('network.json').bus.index.tolist())
print('gen buses unique', sorted(gens.bus.unique()))
