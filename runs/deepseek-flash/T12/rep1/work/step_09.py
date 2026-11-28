import numpy as np, pandas as pd
d=np.load('coef.npz'); lims=pd.read_csv('limits.csv'); lp=pd.read_csv('load_profile.csv')
branches=[f'{k}_{i}' for k in ('line',) for i in range(33)]+[f'trafo_{i}' for i in range(5)]
# limits arrays
def limvec(col):
    s=pd.Series(lims[col].values, index=lims.branch_id.values)
    return s[branches].values
norm=limvec('normal_mw'); emer=limvec('emergency_mw')
P=157.3; h=lp.h.values; T=len(h)
Lo=np.zeros(T); Hi=np.zeros(T); bad=[]
for t in range(T):
    lo=-np.inf; hi=np.inf; ok=True
    for st in d.files:
        if not st.startswith('a_'): continue
        s=st[2:]
        a=d['a_'+s]; b=d['b_'+s]
        Lvec = norm if s=='base' else emer
        mask = ~np.isnan(a)
        for k in np.where(mask)[0]:
            r = a[k]*h[t]; be=b[k]; lm=Lvec[k]
            if abs(be)<1e-9:
                if abs(r)>lm: ok=False;break
            else:
                x1=(lm-r)/be; x2=(-lm-r)/be
                lo=max(lo,min(x1,x2)); hi=min(hi,max(x1,x2))
        if not ok: break
    Lo[t]=lo; Hi[t]=hi
    if not ok: bad.append(t)
print('bad hours',bad)
print('max Lo',Lo.max(),'min Hi',Hi.min())
print(np.round(Lo,2)); print(np.round(Hi,2))
print('t worst lo',Lo.argmax(), 'h',h[Lo.argmax()])
print('P+0.15P',P*1.15,'P-',P)
np.savez('intervals.npz',Lo=Lo,Hi=Hi,h=h)