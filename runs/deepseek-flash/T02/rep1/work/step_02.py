import json, pandas as pd
print(open('task.json').read())
print(pd.read_csv('generators.csv').to_string())
print(pd.read_csv('limits.csv').to_string())
print(pd.read_csv('load_profile.csv').to_string())
