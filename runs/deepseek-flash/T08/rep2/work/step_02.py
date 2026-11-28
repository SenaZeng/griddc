import pandas as pd, json
print(open('task.json').read())
print(open('generators.csv').read())
print(open('limits.csv').read())
print(pd.read_csv('load_profile.csv').head(30))
