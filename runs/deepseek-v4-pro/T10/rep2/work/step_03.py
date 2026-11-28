import pandas as pd
g = pd.read_csv('generators.csv')
print(g.to_string())
print('total p_max', g.p_max_mw.sum())
print('by bus')
print(g.groupby('bus').agg(count=('p_max_mw','size'), total=('p_max_mw','sum')))
print('limits count')
l = pd.read_csv('limits.csv')
print(l.to_string())
