import os, json
print(os.listdir('.'))
print(open('task.json').read())
import pandas as pd
g = pd.read_csv('generators.csv'); print(g)
l = pd.read_csv('limits.csv'); print(l)
lp = pd.read_csv('load_profile.csv'); print(lp.head(), lp.shape, lp.min(), lp.max())