import json, numpy as np, pandas as pd
x=np.load('lp_solution.npy')
gens=pd.read_csv('generators.csv')
p=x[:-1]; dc=x[-1]
print('min p', p.min(), 'max p', p.max())
print('bounds check')
for i,row in gens.iterrows():
    if p[i] < -1e-9 or p[i] > row['p_max_mw']+1e-9:
        print('viol', row['gen_id'], p[i], row['p_max_mw'])
print('sum p', p.sum(), 'load total', 2853.9900000000002, 'sum load+dc', 2853.9900000000002+dc)
print('dc', dc)
print(json.dumps({'value': dc, 'dispatch': dict(zip(gens['gen_id'], p.tolist()))}, indent=2)[:500])