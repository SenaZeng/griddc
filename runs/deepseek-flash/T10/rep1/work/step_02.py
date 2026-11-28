import json, pandas as pd
print(open('task.json').read())
g=pd.read_csv('generators.csv'); print(g.to_string())
l=pd.read_csv('limits.csv'); print(l.to_string())
lp=pd.read_csv('load_profile.csv'); print(lp.head(10)); print(lp.shape)
