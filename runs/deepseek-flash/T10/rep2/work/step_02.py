import json, pandas as pd
print(open('task.json').read())
print(pd.read_csv('generators.csv'))
print(pd.read_csv('limits.csv'))
lp = pd.read_csv('load_profile.csv')
print(lp.head(), lp.shape)
