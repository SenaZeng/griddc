import pickle, pandas as pd, numpy as np

with open('coeffs.pkl','rb') as f:
    coeffs=pickle.load(f)
limits=pd.read_csv('limits.csv')
branch_ids=coeffs['branch_ids']
n_limits=limits.set_index('branch_id')['normal_mw'].to_dict()
print('normal base violations:')
for b in branch_ids:
    typ, idx = b.split('_')[0], int(b.split('_')[1])
    bg = coeffs['bg_line'][idx] if typ=='line' else coeffs['bg_trafo'][idx]
    dc = coeffs['dc_line'][idx] if typ=='line' else coeffs['dc_trafo'][idx]
    lim=n_limits[b]
    if abs(bg)>lim+1e-6:
        print(b,'bg',bg,'dc',dc,'lim',lim,'over by',abs(bg)-lim)
print('done')
