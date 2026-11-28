import os, json
print(os.listdir('.'))
print(open('task.json').read())
import pandas as pd
for f in ['generators.csv','limits.csv']:
    df = pd.read_csv(f)
    print(f, df.shape)
    print(df.head(20))
lp = pd.read_csv('load_profile.csv')
print(lp.shape, lp.head(), lp.describe())