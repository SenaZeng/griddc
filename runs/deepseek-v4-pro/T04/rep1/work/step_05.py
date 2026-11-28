import pandas as pd
g = pd.read_csv('generators.csv')
print(g.p_max_mw.sum())
print(g.groupby('bus').p_max_mw.sum())