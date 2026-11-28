import pandas as pd
gens = pd.read_csv('generators.csv')
print(gens.p_max_mw.sum())
print(gens.groupby('bus').p_max_mw.sum())
print(gens[gens.bus==13])
