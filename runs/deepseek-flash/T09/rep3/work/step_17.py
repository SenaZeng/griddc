import pandas as pd, numpy as np
H=np.load('Hnum.npy')
net_hdr=None
import pandapower as pp
net=pp.from_json('network.json')
gens=pd.read_csv('generators.csv'); lim=pd.read_csv('limits.csv'); lp=pd.read_csv('load_profile.csv')
Pmax_tot=gens.p_max_mw.sum(); Ltot=net.load.p_mw.sum()
alpha=gens.groupby('bus').p_max_mw.sum().reindex(range(24),fill_value=0.0).values/Pmax_tot
Lbus=net.load.groupby('bus').p_mw.sum().reindex(range(24),fill_value=0.0).values
A=H@alpha; B=H@Lbus
Smin=-1e9; Smax=1e9
info=[]
for b in range(38):
    l=lim.normal_mw.values[b]
    a=A[b]; c=B[b]
    if abs(a)<1e-12:
        ok = abs(c)<=l
        info.append((lim.branch_id[b],a,c,None,None,ok))
        continue
    lo=(c-l)/a; hi=(c+l)/a
    if lo>hi: lo,hi=hi,lo
    Smin=max(Smin,lo); Smax=min(Smax,hi)
    info.append((lim.branch_id[b],a,c,lo,hi,True))
print('Smin,Smax',Smin,Smax,'Pmax_tot',Pmax_tot,'Ltot',Ltot)
for r in info: print(r[0], round(r[1],5), round(r[2],3), None if r[3] is None else round(r[3],2), None if r[4] is None else round(r[4],2), r[5])
# rigid
h=lp.h.values
rigid=min(Smax-hh*Ltot for hh in h)
print('rigid',rigid, 'worst h', h[np.argmin(Smax-h*Ltot)])
print('min Smin-h*Ltot', (Smin-h*Ltot).max())
