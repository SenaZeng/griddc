import pandas as pd
h=pd.read_csv('load_profile.csv').h.values
print(h.min(), h.max(), h.mean())
