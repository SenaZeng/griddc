import json, pandas as pd
print(open('task.json').read()[:3000])
print('---generators---')
print(pd.read_csv('generators.csv').to_string())
print('---limits---')
print(pd.read_csv('limits.csv').to_string())
