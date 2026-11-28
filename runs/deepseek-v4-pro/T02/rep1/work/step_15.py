import json
from pathlib import Path
import pandas as pd
gens=pd.read_csv('generators.csv')
# Use validated rounded solution.
value=414.7435
dispatch={}
for _,row in gens.iterrows():
    gid=row['gen_id']
    if gid=='gen_2':
        p=83.7185
    else:
        p=float(row['p_max_mw'])  # all others at max
    dispatch[gid]=p
# verify balance
load=2973.975
print('sum', sum(dispatch.values()), 'load+value', load+value, 'diff', sum(dispatch.values())-(load+value))
print(json.dumps({'value':value,'dispatch':dispatch}, indent=2))
Path('answer.json').write_text(json.dumps({'value':value,'dispatch':dispatch}, indent=2))
print('written')
