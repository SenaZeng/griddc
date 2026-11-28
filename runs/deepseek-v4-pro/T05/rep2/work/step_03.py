import pandas as pd
g=pd.read_csv('generators.csv')
print(g.to_string())
print('columns', g.columns.tolist())
print('sum max', g.max_mw.sum() if 'max_mw' in g.columns else g.iloc[:,-1].sum())
