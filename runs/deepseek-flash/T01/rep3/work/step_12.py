import pandapower as pp, numpy as np, pandas as pd, copy
from pandapower.converter import to_ppc
from pandapower.pypower.makeBdc import makeBdc
from pandapower.pypower.idx_bus import PD
from pandapower.pypower.idx_brch import F_BUS,T_BUS,BR_X
net=pp.from_json('network.json'); gen=pd.read_csv('generators.csv')
ppc=to_ppc(copy.deepcopy(net), init='flat'); ppc['bus'][:,PD]=0.0
Bbus,Bf,Pbusinj,Pfinj,Cft=makeBdc(ppc['bus'],ppc['branch'])
Bbus=Bbus.toarray(); Bf=Bf.toarray()
# my own
br=ppc['branch']; f=br[:,F_BUS].astype(int); t=br[:,T_BUS].astype(int); x=br[:,BR_X]
b=1/x
nb=24
Bm=np.zeros((nb,nb)); Bfm=np.zeros((len(x),nb))
for k in range(len(x)):
    Bm[f[k],f[k]]+=b[k]; Bm[t[k],t[k]]+=b[k]; Bm[f[k],t[k]]-=b[k]; Bm[t[k],f[k]]-=b[k]
    Bfm[k,f[k]]+=b[k]; Bfm[k,t[k]]-=b[k]
print('Bbus diff', np.abs(Bm-Bbus).max(), 'Bf diff', np.abs(Bfm-Bf).max())
loads=net.load.groupby('bus').p_mw.sum()
Ptot=gen.p_max_mw.sum(); Ltot=net.load.p_mw.sum()
Pdc=50.0; factor=(Ltot+Pdc)/Ptot
P=np.zeros(nb)
for _,r in gen.iterrows(): P[int(r.bus)] += r.p_max_mw*factor
for bb,v in loads.items(): P[int(bb)] -= v
P[8]-=Pdc
print('sumP',P.sum())
ref=int(net.ext_grid.bus.iloc[0]); idx=[i for i in range(nb) if i!=ref]
Va=np.zeros(nb); Va[idx]=np.linalg.solve(Bm[np.ix_(idx,idx)],P[idx])
print('Va',np.round(Va,4))
print('resid',np.abs(Bm@Va-P).max())
F=Bfm@Va*100
print('F', np.round(F,2))
