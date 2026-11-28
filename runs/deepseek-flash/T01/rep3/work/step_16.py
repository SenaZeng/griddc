import pandapower as pp, numpy as np, pandas as pd
from scipy.sparse.csgraph import csgraph_from_dense
net=pp.from_json('network.json')
pp.rundcpp(net)
F_pp=np.concatenate([net.res_line.p_from_mw.values, net.res_trafo.p_hv_mw.values])
Sbase=net.sn_mva
nb=len(net.bus)
def build(tapmode):
    f=[];t=[];b=[]
    for _,r in net.line.iterrows():
        vn=net.bus.vn_kv[int(r.from_bus)]
        x=r.x_ohm_per_km*r.length_km*Sbase/vn**2
        f.append(int(r.from_bus)); t.append(int(r.to_bus)); b.append(1/x)
    for _,r in net.trafo.iterrows():
        x=r.vk_percent/100*Sbase/r.sn_mva
        tap=1+(r.tap_pos-r.tap_neutral)*r.tap_step_percent/100
        if tapmode=='none': bb=1/x
        elif tapmode=='div': bb=1/x/tap
        elif tapmode=='mul': bb=1/x*tap
        f.append(int(r.hv_bus)); t.append(int(r.lv_bus)); b.append(bb)
    f=np.array(f);t=np.array(t);b=np.array(b)
    Bbus=np.zeros((nb,nb))
    for k in range(len(b)):
        Bbus[f[k],f[k]]+=b[k]; Bbus[t[k],t[k]]+=b[k]; Bbus[f[k],t[k]]-=b[k]; Bbus[t[k],f[k]]-=b[k]
    return f,t,b,Bbus
def solve(f,t,b,Bbus,P):
    ref=int(net.ext_grid.bus.iloc[0]); idx=[i for i in range(nb) if i!=ref]
    Va=np.zeros(nb); Va[idx]=np.linalg.solve(Bbus[np.ix_(idx,idx)],P[idx])
    return b*(Va[f]-Va[t])
P=np.zeros(nb)
for _,r in net.gen.iterrows(): P[int(r.bus)]+=r.p_mw
for _,r in net.sgen.iterrows(): P[int(r.bus)]+=r.p_mw
for _,r in net.load.iterrows(): P[int(r.bus)]-=r.p_mw
ref=12
for mode in ['none','div','mul']:
    f,t,b,Bbus=build(mode)
    F=solve(f,t,b,Bbus,P)
    print(mode, 'maxdiff', np.abs(F-F_pp).max())
f,t,b,Bbus=build('div')
print(np.round(F_pp,2)); print(np.round(solve(f,t,b,Bbus,P),2))
