import pandas as pd, numpy as np, pandapower as pp
H=np.load('Hnum.npy')
gens=pd.read_csv('generators.csv'); net=pp.from_json('network.json'); lim=pd.read_csv('limits.csv'); lp=pd.read_csv('load_profile.csv')
Pmax_tot=gens.p_max_mw.sum(); Ltot=net.load.p_mw.sum()
alpha=gens.groupby('bus').p_max_mw.sum().reindex(range(24),fill_value=0.0).values/Pmax_tot
Lbus=net.load.groupby('bus').p_mw.sum().reindex(range(24),fill_value=0.0).values
A=H@alpha - H[:,0]
B=H@Lbus - Ltot*H[:,0]
h=lp.h.values; T=len(h); lims=lim.normal_mw.values
# check
S=3388.34955; pdc=S-Ltot
Pbus=alpha*S-Lbus.copy(); Pbus[0]-=pdc
print(A[0]*S-1.0*B[0], (H@Pbus)[0])
Smin=np.zeros(T);Smax=np.zeros(T)
for t in range(T):
    smin=-1e12;smax=1e12
    for b in range(38):
        a=A[b]; c=h[t]*B[b]; l=lims[b]
        if abs(a)<1e-12:
            assert abs(c)<=l+1e-6,(t,b,c,l)
            continue
        lo=(c-l)/a; hi=(c+l)/a
        if lo>hi: lo,hi=hi,lo
        smin=max(smin,lo); smax=min(smax,hi)
    Smin[t]=smin;Smax[t]=smax
np.save('Smin2.npy',Smin); np.save('Smax2.npy',Smax)
print('Smin',Smin.min(),Smin.max(),'Smax',Smax.min(),Smax.max())
ub=Smax-h*Ltot; lb=Smin-h*Ltot
print('rigid',ub.min(),ub.argmin(),h[ub.argmin()])
print('lb max',lb.max())
print('h max',h.max())
print('slack for rigid at worst hour: Smax-S =',(Smax-h*Ltot)[ub.argmin()])
