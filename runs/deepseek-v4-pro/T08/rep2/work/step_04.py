import pandas as pd
limits = pd.read_csv('limits.csv')
pd.set_option('display.max_rows', 100)
print(limits[['branch_id','from_bus','to_bus','normal_mw','emergency_mw']].to_string())
