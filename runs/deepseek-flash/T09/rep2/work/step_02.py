import os
print(os.listdir('.'))
print(open('task.json').read())
print(open('generators.csv').read()[:2000])
print(open('limits.csv').read()[:3000])
import pandas as pd
lp=pd.read_csv('load_profile.csv')
print(lp.head(), lp.shape, lp.iloc[:,1].min(), lp.iloc[:,1].max())
