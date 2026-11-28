import pandas as pd
gen_df = pd.read_csv('generators.csv')
print(gen_df.to_string())
print('sum max', gen_df.max_mw.sum())
print('groupby bus')
print(gen_df.groupby('bus').agg(count=('max_mw','size'), total=('max_mw','sum')))
