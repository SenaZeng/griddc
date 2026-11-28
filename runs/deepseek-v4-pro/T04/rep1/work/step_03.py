import pandas as pd
for f in ['generators.csv','limits.csv','load_profile.csv']:
    print('---', f)
    print(pd.read_csv(f).to_string())
