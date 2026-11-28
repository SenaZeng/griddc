import pandas as pd
profile = pd.read_csv('load_profile.csv')
print(profile)
print('h max', profile.h.max(), 'min', profile.h.min())
