src = r'''
import numpy as np, pandas as pd, pickle, json
dd=pickle.load(open('coef.pkl','rb')); res=dd['res']; Lsum=dd['Lsum']; P=dd['P']
lim=pd.read_csv('limits.csv'); lp=pd.read_csv('load_profile.csv')
bids=list(lim.branch_id); nb=len(bids); norm=lim.normal_mw.values; emer=lim.emergency_mw.values
T=168
d=np.load('d_m.npy'); r=np.load('r_m.npy')
def check(d,r,verbose=True):
    ok=True
    C=np.cumsum(d); R=np.cumsum(r)
    if d.min()<-1e-9 or d.max()>0.3*P+1e-9: print('d bounds fail'); ok=False
    if r.min()<-1e-9 or r.max()>0.15*P+1e-9: print('r bounds fail'); ok=False
    for t in range(T):
        lo_c = C[t-6] if t-6>=0 else 0.0
        if R[t] < lo_c-1e-7 or R[t] > C[t]+1e-7: print('window fail at',t+1,R[t]-lo_c,R[t]-C[t]); ok=False; break
    if abs(R[-1]-C[-1])>1e-7: print('end fail',R[-1]-C[-1]); ok=False
    x=P-d+r
    if x.min()< -1e-9: print('x negative'); ok=False
    worst=0; worstinfo=None
    for t in range(T):
        L=lp.h.values[t]*Lsum
        f=res['base']['c0']+res['base']['cL']*L+res['base']['cx']*x[t]
        u=np.max(np.abs(f)/norm)
        if u>worst: worst=u; worstinfo=(t+1,'base',bids[int(np.argmax(np.abs(f)/norm))])
        for k,name in enumerate(bids):
            if name not in res: continue
            f2=res[name]['c0']+res[name]['cL']*L+res[name]['cx']*x[t]
            mask=np.ones(nb,bool); mask[k]=False
            u2=np.max(np.abs(f2[mask])/emer[mask])
            if u2>worst: worst=u2; worstinfo=(t+1,name,bids[int(np.argmax(np.where(mask,np.abs(f2)/emer,0)))])
    if verbose: print('worst utilization ratio', worst, worstinfo)
    return ok, worst
ok,w=check(d,r)
print('feasible:',ok, 'sum d', d.sum())
# rounded versions
for nd in [6,4]:
    d2=np.round(d,nd); r2=np.round(r,nd)
    print('--- rounding',nd); check(d2,r2)
'''
open('val.py','w').write(src); exec(compile(src,'val.py','exec'))
