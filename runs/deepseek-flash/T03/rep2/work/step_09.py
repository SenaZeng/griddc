import pickle, numpy as np, pandas as pd
coeff = pickle.load(open('coeff.pkl','rb'))
lim = pd.read_csv('limits.csv').set_index('branch_id')

def analyze(key, limit_col):
    f0, d, bs = coeff[key]
    res=[]
    for a,dd,b in zip(f0,d,bs):
        lim_mw = lim.loc[b, limit_col]
        if abs(dd) < 1e-12:
            cand = np.inf if abs(a)<=lim_mw else -np.inf
        else:
            cand = max((-lim_mw-a)/dd, (lim_mw-a)/dd)
        res.append((cand,b,a,dd,lim_mw))
    return res

Dmax=0.0; note=[]
for key in coeff:
    for cand,b,a,dd,lm in analyze(key,'normal_mw' if key is None else 'emergency_mw'):
        if cand < Dmax or Dmax==0.0:
            if cand<Dmax or not note: Dmax=min(Dmax, cand) if note else cand
        note.append((cand, key, b, a, dd, lm))
note.sort(key=lambda x: x[0])
for row in note[:12]:
    print('D=%.4f  case=%s branch=%s f0=%.3f d=%.4f lim=%.2f'%(row[0],row[1],row[2],row[3],row[4],row[5]))
print('Dmax=',note[0][0])
