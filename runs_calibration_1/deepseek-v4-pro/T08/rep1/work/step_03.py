import pandas as pd, json
lim=pd.read_csv('limits.csv')
print(lim.to_string())
print('load_profile')
lp=pd.read_csv('load_profile.csv')
print(lp)
print(lp.columns, lp.shape)
