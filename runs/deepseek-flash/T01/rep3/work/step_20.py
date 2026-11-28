import pandapower as pp, numpy as np, pandas as pd
from scipy.optimize import linprog
net=pp.from_json('network.json'); gen=pd.read_csv('generators.csv'); lim=pd.read_csv('limits.csv')
print('shunt p_mw', net.shunt.p_mw.values)
Sbase=net.sn_mva; nb=len(net.bus)
f=[];t=[];b=[]
for _,r in net.line.iterrows():
    vn=net.bus.vn_kv[int(r.from_bus)]
    x=r.x_ohm_per_km*r.length_km*Sbase/vn**2
    f.append(int(r.from_bus));t.append(int(r.to_bus));b.append(1/x)
for _,r in net.trafo.iterrows():
    x=r.vk_percent/100*Sbase/r.sn_mva
    tap=1+(r.tap_pos-r.tap_neutral)*r.tap_step_percent/100
    f.append(int(r.hv_bus));t.append(int(r.lv_bus));b.append(1/x/tap)
f=np.array(f);t=np.array(t);b=np.array(b)
Bbus=np.zeros((nb,nb))
for k in range(len(b)):
    Bbus[f[k],f[k]]+=b[k];Bbus[t[k],t[k]]+=b[k];Bbus[f[k],t[k]]-=b[k];Bbus[t[k],f[k]]-=b[k]
ref=int(net.ext_grid.bus.iloc[0]); idx=[i for i in range(nb) if i!=ref]
M=np.zeros((len(b),nb))
for k in range(len(b)): M[k,f[k]]+=b[k]; M[k,t[k]]-=b[k]
# flow = M @ Va, Va = T @ P  (T maps injections to angles)
T=np.zeros((nb,nb))
T[np.ix_(idx,idx)]=np.linalg.inv(Bbus[np.ix_(idx,idx)])
PTDF=M@T   # flow per unit injection
Ltot=net.load.p_mw.sum(); Ptot=gen.p_max_mw.sum()
bg=np.zeros(nb)
for _,r in net.load.iterrows(): bg[int(r.bus)]+=r.p_mw
def Pbus(Pdc):
    fac=(Ltot+Pdc)/Ptot; P=np.zeros(nb)
    for _,r in gen.iterrows(): P[int(r.bus)]+=r.p_max_mw*fac
    P-=bg; P[8]+=Pdc  # note: P is injection; data center consumes -> negative
    return P
P0=Pbus(0.0); dP=np.array([-1.0 if i==8 else 0 for i in range(nb)])+np.array([sum(r.p_max_mw for _,r in gen.iterrows() if int(r.bus)==i) for i in range(nb)])/Ptot
F0=PTDF@P0; dF=PTDF@dP
Lv=lim.normal_mw.values
# LP: max p s.t. -L <= F0+p*dF <= L ; with pf=-dF, -pf*p <= L-F0 etc
res=linprog(c=[-1.0], A_ub=np.vstack([dF,-dF]), b_ub=np.concatenate([Lv-F0,Lv+F0]), bounds=[(0,None)], method='highs')
print(res.status, res.fun, -res.fun)
print('max ratio check', np.max(np.abs(F0+dF*246.23)/Lv))
print('binding branches:')
Pdc=-res.fun
F=F0+dF*Pdc
for k in range(len(F)):
    if abs(abs(F[k])-Lv[k])<1e-6: print(lim.branch_id[k], F[k], Lv[k])
print('value', Pdc)
if res.status==0:
    import json; json.dump({"value": round(float(Pdc),2)}, open('answer.json','w'))
    print(open('answer.json').read())
