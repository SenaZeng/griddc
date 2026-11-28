import numpy as np, json
sol=np.load('solution_raw.npz', allow_pickle=True)
P=sol['P']; Pdc=float(sol['Pdc']); gen_ids=[str(x) for x in sol['gen_ids']]
dispatch={gid: float(P[i]) for i,gid in enumerate(gen_ids)}
answer={'value': Pdc, 'dispatch': dispatch}
with open('answer.json','w') as f:
    json.dump(answer, f, indent=2)
print(json.dumps(answer, indent=2))
# quick validate JSON and all units
import pandas as pd
gen_df=pd.read_csv('generators.csv')
missing=[g for g in gen_df.gen_id if g not in dispatch]
print('missing', missing)
print('num dispatch', len(dispatch))
print('sum', sum(dispatch.values()))
