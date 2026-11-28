import os, json
print(os.listdir('.'))
print(open('task.json').read())
import pandas as pd
g = pd.read_csv('generators.csv'); print(g)
lim = pd.read_csv('limits.csv'); print(lim)
lp = pd.read_csv('load_profile.csv'); print(lp.head(), lp.shape, lp.describe())