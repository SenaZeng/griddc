import pickle, pandas as pd, numpy as np

with open('coeffs.pkl','rb') as f:
    coeffs=pickle.load(f)
limits=pd.read_csv('limits.csv')
branch_ids=coeffs['branch_ids']; connected=coeffs['connected']
e_limits=limits.set_index('branch_id')['emergency_mw'].to_dict()
print('N-1 base violations:')
count=0
for j, conn in zip(branch_ids, connected):
    if not conn: continue
    out=coeffs['outages'][j]
    for b in branch_ids:
        if b==j: continue
        typ, idx = b.split('_')[0], int(b.split('_')[1])
        bg = out['bg_line'][idx] if typ=='line' else out['bg_trafo'][idx]
        dc = out['dc_line'][idx] if typ=='line' else out['dc_trafo'][idx]
        lim=e_limits[b]
        if abs(bg)>lim+1e-6:
            print('outage',j,'branch',b,'bg',bg,'dc',dc,'lim',lim,'over',abs(bg)-lim)
            count+=1
            if count>20: break
    if count>20: break
print('total printed', count)
