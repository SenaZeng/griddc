import numpy as np, pandas as pd, pickle
M=pickle.load(open('model.pkl','rb'))
A=M['A']; c=M['c']; limits=M['limits']; pmax_bus=M['pmax_bus']; loads=M['loads']; Ltot0=M['Ltot0']; Gtot=M['Gtot']
prof=pd.read_csv('load_profile.csv'); hs=prof.h.values; T=24
def basevec(h):
    p=np.zeros(24); p+=h*Ltot0/Gtot*pmax_bus
    for _,l in loads.iterrows(): p[int(l.bus)]-=h*l.p_mw
    return p
def bound(h):
    a=A@basevec(h); ub=np.inf
    for l in range(38):
        L=limits[l]
        if abs(c[l])>1e-12:
            ub=min(ub,(L-a[l])/c[l] if c[l]>0 else (-L-a[l])/c[l])
    return ub
print('rigid bounds: h=1.0 ->', repr(bound(1.0)), ' h=0.99 ->', repr(bound(0.99)))
P=(bound(0.99)+2*bound(1.0))/2.4
print('P analytic', repr(P))
d=np.zeros(T); r=np.zeros(T)
d[16]=P-bound(0.99); d[17]=P-bound(1.0); d[18]=P-bound(1.0)
r[19:23]=0.15*P
print(d.sum(), r.sum(), 0.6*P)
worst=-1e9; arg=None
for t in range(T):
    Pc=P-d[t]+r[t]
    f=A@(basevec(hs[t])+(pmax_bus/Gtot-(np.arange(24)==22))*Pc)
    v=(np.abs(f)-limits).max()
    if v>worst: worst=v; arg=t+1
print('worst violation', worst, 'hour', arg)
print('min margins per hour:', [round(float((limits-np.abs(A@(basevec(hs[t])+(pmax_bus/Gtot-(np.arange(24)==22))*(P-d[t]+r[t])))).min()),4) for t in range(T)])
print('d',d.round(4)); print('r',r.round(4))
