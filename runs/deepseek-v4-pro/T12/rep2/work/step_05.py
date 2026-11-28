import pandas as pd
lp=pd.read_csv('load_profile.csv')
print(lp.h.max(), lp.h.min())