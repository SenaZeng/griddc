import pandas as pd
pd.set_option('display.max_rows', 200)
pd.set_option('display.width', 250)
pd.set_option('display.max_colwidth', 100)
df = pd.read_csv('generators.csv')
print(df.to_string())
print(df.columns.tolist())
print(df.shape)
