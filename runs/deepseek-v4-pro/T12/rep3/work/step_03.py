import pandas as pd
gens=pd.read_csv('generators.csv')
limits=pd.read_csv('limits.csv')
print(gens.to_string())
print(limits.to_string())
print('total pmax', gens.p_max_mw.sum())
