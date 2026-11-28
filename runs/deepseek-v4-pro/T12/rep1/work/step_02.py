import json, pandas as pd, os
for f in ['task.json','generators.csv','limits.csv','load_profile.csv']:
    print('---', f)
    if f.endswith('.json'):
        with open(f) as fh: print(fh.read()[:1000])
    else:
        print(pd.read_csv(f).head())
        print('shape', pd.read_csv(f).shape)
        print(pd.read_csv(f).dtypes)
