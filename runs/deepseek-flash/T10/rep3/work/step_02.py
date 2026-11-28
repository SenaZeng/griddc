import pandas as pd, json
from pathlib import Path
print(Path('generators.csv').read_text()[:800])
print('---')
print(Path('limits.csv').read_text()[:1200])
print('---')
print(Path('task.json').read_text())
lp = pd.read_csv('load_profile.csv')
print(lp.shape, lp.columns.tolist())
print(lp.head())
print(lp.describe())