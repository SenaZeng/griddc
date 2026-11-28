import json, pandas as pd
print(open('answer.json').read())
df = pd.read_csv('constraints_check.csv')
print(df[df.ratio>=0.999].to_string())
print('num constraints checked:', len(df), 'max ratio below 0.999:', df[df.ratio<0.999].ratio.max())