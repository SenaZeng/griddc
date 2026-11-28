import pandas as pd, json
print(open('task.json').read())
g=pd.read_csv('generators.csv'); print(g)
l=pd.read_csv('limits.csv'); print(l)
lp=pd.read_csv('load_profile.csv'); print(lp.head(), len(lp))
print(lp.describe())