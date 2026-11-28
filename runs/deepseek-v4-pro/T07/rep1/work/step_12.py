import pandas as pd
lp=pd.read_csv('load_profile.csv')
print(lp.shape)
print(lp.head())
print(lp.tail())
print('hours', lp.hour.tolist())
print('min max h', lp.h.min(), lp.h.max())
