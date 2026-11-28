src = r'''
import numpy as np, pandas as pd, pickle, json
d = pickle.load(open('coef.pkl','rb')); res=d['res']; Lsum=d['Lsum']; P=d['P']
lim = pd.read_csv('limits.csv'); lp = pd.read_csv('load_profile.csv')
bids=list(lim.branch_id); nb=len(bids)
norm=lim.normal_mw.values; emer=lim.emergency_mw.values
constraints=[]  # (topoName, j, limit)
for j in range(nb): constraints.append(('base', j, norm[j]))
for k,name in enumerate(bids):
    if name not in res: continue
    for j in range(nb):
        if j==k: continue
        constraints.append((name, j, emer[j]))
print('num constraints', len(constraints))
# precompute a-coefficient arrays
rows=[]
for (name,j,lm) in constraints:
    c0=res[name]['c0'][j]; cL=res[name]['cL'][j]; cx=res[name]['cx'][j]
    if np.isnan(c0): print('NaN!',name,j)
    rows.append((c0,cL,cx,lm,name,j))
print('nan count', sum(1 for r in rows if any(np.isnan(v) for v in r[:3])))

lo=np.full(168,-1e9); hi=np.full(168,1e9)
viol=[]
for t in range(168):
    L = lp.h.values[t]*Lsum
    for (c0,cL,cx,lm,name,j) in rows:
        a = c0 + cL*L; b = cx
        if abs(b) < 1e-12:
            if abs(a) > lm+1e-9: viol.append((t,name,j,a,lm))
        else:
            x1=(-lm-a)/b; x2=(lm-a)/b
            l,h=min(x1,x2),max(x1,x2)
            if l>lo[t]: lo[t]=l
            if h<hi[t]: hi[t]=h
print('violations (x-independent):', len(viol), viol[:5])
print('bounds sample:')
for t in range(0,168,12):
    print(t+1, round(lo[t],3), round(hi[t],3))
print('infeasible hours (lo>hi):', [(t+1, round(lo[t],2), round(hi[t],2)) for t in range(168) if lo[t]>hi[t]+1e-9])
np.save('lo.npy',lo); np.save('hi.npy',hi)
print('min lo', lo.min(), 'max hi', hi.max())
print('hours with lo > P:', np.sum(lo>P), ' hours with hi < P:', np.sum(hi<P))
print('lo-P max', (lo-P).max(), 'P-hi max', (P-hi).max())
'''
open('bounds.py','w').write(src); exec(compile(src,'bounds.py','exec'))
