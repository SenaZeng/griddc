import pandas as pd
g=pd.read_csv('generators.csv')
print(g.p_max_mw.sum())
print(g.groupby(g.gen_id.str.split('_').str[0]).p_max_mw.sum())