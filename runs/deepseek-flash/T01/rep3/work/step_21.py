import pandapower as pp, numpy as np, pandas as pd, json
from scipy.optimize import linprog
net=pp.from_json('network.json'); gen=pd.read_csv('generators.csv'); lim=pd.read_csv('limits.csv')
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
T=np.zeros((nb,nb)); T[np.ix_(idx,idx)]=np.linalg.inv(Bbus[np.ix_(idx,idx)])
PTDF=M@T
Ltot=net.load.p_mw.sum(); Ptot=gen.p_max_mw.sum()
bg=np.zeros(nb)
for _,r in net.load.iterrows(): bg[int(r.bus)]+=r.p_mw
gpm=np.zeros(nb)
for _,r in gen.iterrows(): gpm[int(r.bus)]+=r.p_max_mw
def Pbus(Pdc):
    return gpm*(Ltot+Pdc)/Ptot - bg - np.eye(nb)[8]*Pdc
P0=Pbus(0.0); dP=gpm/Ptot - np.eye(nb)[8]
print('sum P0',P0.sum(),'sum dP',dP.sum())
F0=PTDF@P0; dF=PTDF@dP
Lv=lim.normal_mw.values
res=linprog(c=[-1.0], A_ub=np.concatenate([dF,-dF]).reshape(-1,1), b_ub=np.concatenate([Lv-F0,Lv+F0]), bounds=[(0,None)], method='highs')
print(res.status, res.message)
Pdc=-res.fun
print('Pdc max', Pdc)
F=F0+dF*Pdc
print('max ratio', np.max(np.abs(F)/Lv))
print('binding:', [(lim.branch_id[k], round(F[k],3), Lv[k]) for k in range(len(F)) if abs(abs(F[k])-Lv[k])<1e-6])
print('F at ans', np.round(F,2))
json.dump({"value": round(float(Pdc),2)}, open('answer.json','w'))
print(open('answer.json').read())
np.save('check.npy', np.array([Pdc]))
