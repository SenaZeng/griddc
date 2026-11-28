import pandas as pd
import json
print('task', json.load(open('task.json')))
print('gen')
print(pd.read_csv('generators.csv').head())
print(pd.read_csv('generators.csv').to_string())
print('limits')
print(pd.read_csv('limits.csv').to_string())
print('load profile')
lp=pd.read_csv('load_profile.csv')
print(lp.head(), lp.tail(), lp.shape)