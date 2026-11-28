import numpy as np, pandas as pd, pickle
from scipy.optimize import linprog
# quick recompute intervals? load schedule and coeffs? Use saved schedule and compute deficits from saved? Let's compute U from coeffs.
with open('coeffs_v2.pkl','rb') as f: coeffs=pickle.load(f)
limits=pd.read_csv('limits.csv'); profile=pd.read_csv('load_profile.csv')
branch_ids=coeffs['branch_ids']; connected=coeffs['connected']
n_limits=limits.set_index('branch_id')['normal_mw'].to_dict(); e_limits=limits.set_index('branch_id')['emergency_mw'].to_dict()
normal_cons=[]
for b in branch_ids:
    typ,idx=b.split('_')[0],int(b.split('_')[1]); bg=coeffs['bg_line'][idx] if typ=='line' else coeffs['bg_trafo'][idx]; dc=coeffs['dc_line'][idx] if typ=='line' else coeffs['dc_trafo'][idx]; normal_cons.append((b,bg,dc,n_limits[b]))
n1_cons=[]
for j,conn in zip(branch_ids,connected):
    if not conn: continue
    out=coeffs['outages'][j]
    for b in branch_ids:
        if b==j: continue
        typ,idx=b.split('_')[0],int(b.split('_')[1]); bg=out['bg_line'][idx] if typ=='line' else out['bg_trafo'][idx]; dc=out['dc_line'][idx] if typ=='line' else out['dc_trafo'][idx]; n1_cons.append((j,b,bg,dc,e_limits[b]))
def Uof(h):
    U=np.inf; L=-np.inf
    for b,bg,dc,lim in normal_cons:
        base=bg*h
        lo=(-lim-base)/dc; hi=(lim-base)/dc
        if lo>hi: lo,hi=hi,lo
        L=max(L,lo); U=min(U,hi)
    for j,b,bg,dc,lim in n1_cons:
        base=bg*h
        lo=(-lim-base)/dc; hi=(lim-base)/dc
        if lo>hi: lo,hi=hi,lo
        L=max(L,lo); U=min(U,hi)
    return U
P=157.3
defs=np.array([max(0,P-Uof(h)) for h in profile['h'].values])
print('total deficit', defs.sum())
# rolling 6h sums
roll=np.convolve(defs,np.ones(6),'valid')
print('max rolling 6h deficit', roll.max(), 'at', np.argmax(roll)+1)
print('phi*P from LP', 0.05667611290773846*P)
# rolling 7? due to age C(t-6) maybe max over intervals length 6
