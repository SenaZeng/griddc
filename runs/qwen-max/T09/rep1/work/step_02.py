import os, json
print(os.listdir('.'))
print(open('task.json').read())
import pandas as pd
print(pd.read_csv('generators.csv'))
print(pd.read_csv('limits.csv'))
lp = pd.read_csv('load_profile.csv')
print(lp.head(), lp.shape)