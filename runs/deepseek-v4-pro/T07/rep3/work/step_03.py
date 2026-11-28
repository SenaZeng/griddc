import pandas as pd
for f in ['generators.csv','limits.csv']:
    df=pd.read_csv(f)
    print(f, df.shape)
    print(df.to_string())
