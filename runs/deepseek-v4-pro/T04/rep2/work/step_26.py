import numpy as np, pandas as pd, json, os
gens=pd.read_csv('generators.csv')
d=np.load('lp_result.npz')
g=d['x'][:len(gens)]
x=float(d['x'][len(gens)])
dispatch={row.gen_id: float(g[i]) for i,row in gens.iterrows()}
ans={'value': x, 'dispatch': dispatch}
# make all values JSON serializable (floats)
print(json.dumps(ans, indent=2))
with open('answer.json','w') as f:
    json.dump(ans, f, indent=2)
print('written', os.path.getcwd(), os.path.exists('answer.json'))
