import os, json
print(os.listdir('.'))
print(open('task.json').read())
print(open('generators.csv').read())
print(open('limits.csv').read())
import pandas as pd
lp = pd.read_csv('load_profile.csv')
print(lp.head(), lp.shape)
print(lp.describe())