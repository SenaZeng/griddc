import pandas as pd, numpy as np, pandapower as pp
H=np.load('Hnum.npy')
net=pp.from_json('network.json')
gens=pd.read_csv('generators.csv'); lim=pd.read_csv('limits.csv'); lp=pd.read_csv('load_profile.csv')
Pmax_tot=gens.p_max_mw.sum(); Ltot=net.load.p_mw.sum()
alpha=gens.groupby('bus').p_max_mw.sum().reindex(range(24),fill_value=0.0).values/Pmax_tot
Lbus=net.load.groupby('bus').p_mw.sum().reindex(range(24),fill_value=0.0).values
A=H@alpha; B=H@Lbus
h=lp.h.values; T=len(h); lims=lim.normal_mw.values
Smin=np.zeros(T); Smax=np.zeros(T)
for t in range(T):
    smin=-1e12; smax=1e12
    for b in range(38):
        a=A[b]; c=h[t]*B[b]; l=lims[b]
        if abs(a)<1e-12:
            assert abs(c)<=l+1e-9, (t,b,c,l)
            continue
        lo=(c-l)/a; hi=(c+l)/a
        if lo>hi: lo,hi=hi,lo
        smin=max(smin,lo); smax=min(smax,hi)
    Smin[t]=smin; Smax[t]=smax
print('h range',h.min(),h.max())
print('Smin range',Smin.min(),Smin.max(),'Smax range',Smax.min(),Smax.max())
for t in range(0,10): print(t,h[t],round(Smin[t],2),round(Smax[t],2))
# rigid
ub=(Smax-h*Ltot); lb=(Smin-h*Ltot)
print('rigid ub min',ub.min(),'at',ub.argmin(),'h',h[ub.argmin()])
print('rigid lb max',lb.max(),'at',lb.argmax(),'h',h[lb.argmax()])
print('Pmax_tot',Pmax_tot)
np.save('Smin.npy',Smin); np.save('Smax.npy',Smax)
