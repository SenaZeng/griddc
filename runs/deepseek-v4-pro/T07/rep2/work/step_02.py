import pandas as pd, json
for f in ['generators.csv','limits.csv','load_profile.csv','task.json']:
    print('---', f)
    if f.endswith('.csv'):
        df = pd.read_csv(f)
        print(df.head())
        print(df.tail())
    else:
        with open(f) as fh:
            print(json.load(fh))
