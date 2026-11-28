src = r'''
import numpy as np, pandas as pd, pickle, json
d = pickle.load(open('coef.pkl','rb')); res=d['res']; Lsum=d['Lsum']; P=d['P']
lim = pd.read_csv('limits.csv'); lp = pd.read_csv('load_profile.csv')
bid_list = list(lim.branch_id)
print('nan in base?', np.any(np.isnan(res['base']['c0'])))
for name in ['line_0','trafo_0','line_31']:
    print(name, res[name]['c0'][:3], np.isnan(res[name]['c0']).sum())
'''
open('chk.py','w').write(src); exec(compile(src,'chk.py','exec'))
