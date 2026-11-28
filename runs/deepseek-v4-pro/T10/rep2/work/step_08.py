import numpy as np, pandas as pd
d=np.load('coeffs.npz')
F_bg=d['F_bg']; F_dc=d['F_dc']; L=d['L']; B=d['B'][0]
limits=pd.read_csv('limits.csv')
lp=pd.read_csv('load_profile.csv')
h=lp.h.values.astype(float)
T=len(h)
lb=np.full(T, -np.inf)
ub=np.full(T, np.inf)
# for each branch
for i in range(len(L)):
    Fb=F_bg[i]; Fd=F_dc[i]; lim=L[i]
    if Fd>0:
        # x <= (lim - h*Fb)/Fd; x >= -(lim+h*Fb)/Fd
        ub=np.minimum(ub, (lim - h*Fb)/Fd)
        lb=np.maximum(lb, -(lim + h*Fb)/Fd)
    elif Fd<0:
        # Fd*x <= lim-hFb => x >= (lim-hFb)/Fd
        # -Fd*x <= lim+hFb => x <= (lim+hFb)/(-Fd)
        lb=np.maximum(lb, (lim - h*Fb)/Fd)
        ub=np.minimum(ub, (lim + h*Fb)/(-Fd))
    else:
        ok=np.abs(h*Fb)<=lim
        if not ok.all():
            print('infeasible no x branch', i, limits.branch_id[i])
            lb[:]=np.inf
print('lb/ub stats')
print(pd.DataFrame({'h':h,'lb':lb,'ub':ub}).describe())
print('min ub', ub.min(), 'at hour', np.argmin(ub)+1, 'h', h[np.argmin(ub)])
print('max lb', lb.max(), 'at hour', np.argmax(lb)+1, 'h', h[np.argmax(lb)])
print('max gap ub-lb', (ub-lb).max())
# Check which hours ub<lb infeasible (no x)
infeas=(ub<lb)
print('infeas hours', infeas.sum())
np.savez('bounds.npz', lb=lb, ub=ub, h=h)
