import os, json
print(os.listdir('.'))
print(open('task.json').read())
import pandas as pd
g=pd.read_csv('generators.csv'); l=pd.read_csv('limits.csv'); lp=pd.read_csv('load_profile.csv')
print(g); print(l); print(lp.head(), len(lp))