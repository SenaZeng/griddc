import json, numpy as np, pandas as pd
gens = pd.read_csv('generators.csv')
x = np.load('opt_x.npy')
Pdc = float(x[0]); p = x[1:]
dispatch = {row.gen_id: float(p[i]) for i,row in gens.iterrows()}
ans = {'value': Pdc, 'dispatch': dispatch}
with open('answer.json','w') as f:
    json.dump(ans, f, indent=2)
print(open('answer.json').read())
print('len dispatch', len(dispatch))
print('sum dispatch', sum(dispatch.values()))
# check all generator ids from csv present
print('missing', set(gens.gen_id)-set(dispatch.keys()))
