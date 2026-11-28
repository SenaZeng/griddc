import pandas as pd, json
print(open('task.json').read())
print(pd.read_csv('generators.csv').to_string())
print(pd.read_csv('limits.csv').to_string())
lp=pd.read_csv('load_profile.csv'); print(lp.head()); print(lp.shape); print(lp.columns.tolist())
