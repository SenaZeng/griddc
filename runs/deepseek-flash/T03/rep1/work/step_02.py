import pandas as pd, json
print(open('task.json').read())
print(pd.read_csv('generators.csv'))
print(pd.read_csv('limits.csv'))
print(pd.read_csv('load_profile.csv'))
