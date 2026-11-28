import json, pandas as pd
print(json.load(open('task.json')))
print(open('generators.csv').read())
print(open('limits.csv').read())
df=pd.read_csv('load_profile.csv'); print(df.head()); print(df.shape); print(df.describe())
