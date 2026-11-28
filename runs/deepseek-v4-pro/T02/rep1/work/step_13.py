import pandas as pd
from pathlib import Path
print(pd.read_csv('load_profile.csv').to_string())
print(pd.read_csv('load_profile.csv').columns.tolist())
