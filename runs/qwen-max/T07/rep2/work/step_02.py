import os, json
print(os.listdir('.'))
print(open('task.json').read())
import pandas as pd
print(pd.read_csv('generators.csv'))
print(pd.read_csv('limits.csv').head(30))
print(pd.read_csv('load_profile.csv').head())