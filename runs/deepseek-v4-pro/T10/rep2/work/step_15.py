import numpy as np, pandas as pd
d=np.load('coeffs_t.npz')
F_bg_line=d['F_bg_line']; F_dc_line=d['F_dc_line']; F_bg_trafo=d['F_bg_trafo']; F_dc_trafo=d['F_dc_trafo']
dpi=np.load('coeffs_pi.npz')
print('line diff', np.max(np.abs(d['F_bg_line']-dpi['F_bg_line'])), np.max(np.abs(d['F_dc_line']-dpi['F_dc_line'])))
print('trafo diff', np.max(np.abs(d['F_bg_trafo']-dpi['F_bg_trafo'])), np.max(np.abs(d['F_dc_trafo']-dpi['F_dc_trafo'])))
limits=pd.read_csv('limits.csv')
F_bg=[]; F_dc=[]; L=[]
for _, row in limits.iterrows():
    bid=row.branch_id; typ,idx=bid.rsplit('_',1); idx=int(idx)
    if typ=='line':
        F_bg.append(F_bg_line[idx]); F_dc.append(F_dc_line[idx])
    elif typ=='trafo':
        F_bg.append(F_bg_trafo[idx]); F_dc.append(F_dc_trafo[idx])
    L.append(row.normal_mw)
F_bg=np.array(F_bg); F_dc=np.array(F_dc); L=np.array(L)
np.savez('coeffs.npz', F_bg=F_bg, F_dc=F_dc, L=L, B=d['B'], total_cap=d['total_cap'])
lp=pd.read_csv('load_profile.csv'); h=lp.h.values.astype(float); T=len(h)
lb=np.full(T,-np.inf); ub=np.full(T,np.inf)
for i in range(len(L)):
    Fb=F_bg[i]; Fd=F_dc[i]; lim=L[i]
    if Fd>0:
        ub=np.minimum(ub,(lim-h*Fb)/Fd)
        lb=np.maximum(lb,-(lim+h*Fb)/Fd)
    elif Fd<0:
        lb=np.maximum(lb,(lim-h*Fb)/Fd)
        ub=np.minimum(ub,(lim+h*Fb)/(-Fd))
    else:
        if not (np.abs(h*Fb)<=lim).all(): print('infeasible')
np.savez('bounds.npz', lb=lb, ub=ub, h=h)
# rigid
Pmax=np.inf
for i in range(len(L)):
    Fb=F_bg[i]; Fd=F_dc[i]; lim=L[i]
    if Fd>0:
        Pmax=min(Pmax, ((lim-h*Fb)/Fd).min())
    elif Fd<0:
        Pmax=min(Pmax, ((lim+h*Fb)/(-Fd)).min())
    else:
        pass
print('rigid Pmax', Pmax)
print('min ub', ub.min(), 'at', np.argmin(ub)+1)
print('max lb', lb.max())
