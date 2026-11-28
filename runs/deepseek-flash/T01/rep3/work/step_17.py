import pandapower as pp, numpy as np, pandas as pd
net=pp.from_json('network.json')
gen=pd.read_csv('generators.csv'); lim=pd.read_csv('limits.csv')
Sbase=net.sn_mva; nb=len(net.bus)
f=[];t=[];b=[]
for _,r in net.line.iterrows():
    vn=net.bus.vn_kv[int(r.from_bus)]
    x=r.x_ohm_per_km*r.length_km*Sbase/vn**2
    f.append(int(r.from_bus)); t.append(int(r.to_bus)); b.append(1/x)
for _,r in net.trafo.iterrows():
    x=r.vk_percent/100*Sbase/r.sn_mva
    tap=1+(r.tap_pos-r.tap_neutral)*r.tap_step_percent/100
    f.append(int(r.hv_bus)); t.append(int(r.lv_bus)); b.append(1/x/tap)
f=np.array(f);t=np.array(t);b=np.array(b)
Bbus=np.zeros((nb,nb))
for k in range(len(b)):
    Bbus[f[k],f[k]]+=b[k]; Bbus[t[k],t[k]]+=b[k]; Bbus[f[k],t[k]]-=b[k]; Bbus[t[k],f[k]]-=b[k]
ref=int(net.ext_grid.bus.iloc[0]); idx=[i for i in range(nb) if i!=ref]
def solve(P):
    Va=np.zeros(nb); Va[idx]=np.linalg.solve(Bbus[np.ix_(idx,idx)],P[idx])
    return b*(Va[f]-Va[t])
Ltot=net.load.p_mw.sum(); Ptot=gen.p_max_mw.sum()
loads=net.load.groupby('bus').p_mw.sum()
def Pbus(Pdc):
    P=np.zeros(nb); fac=(Ltot+Pdc)/Ptot
    for _,r in gen.iterrows(): P[int(r.bus)]+=r.p_max_mw*fac
    for bb,v in loads.items(): P[int(bb)]-=v
    P[8]-=Pdc
    return P
P0=Pbus(0.0); print('sum P0',P0.sum())
F0=solve(P0)
dP=Pbus(1.0)-P0
dF=solve(dP)
print('dF', np.round(dF,4))
print('F0', np.round(F0,2))
# limits
limv=[]
for _,r in lim.iterrows():
    limv.append(r.normal_mw)
limv=np.array(limv)
print('branches',len(limv), len(F0))
# constraints -L <= F0 + p*dF <= L
lo=-np.inf; hi=np.inf
for k in range(len(F0)):
    L=limv[k]; a=F0[k]; c=dF[k]
    # a + p c <= L  and a + p c >= -L
    for sign,target in ((1,L),(-1,-L)):
        pass
    # solve
    cons=[]
    if abs(c)<1e-12:
        if abs(a)>L: print('infeasible branch',k,lim.branch_id[k],a,L)
    else:
        p1=(L-a)/c; p2=(-L-a)/c
        pmin,pmax=min(p1,p2),max(p1,p2)
        if pmax<lo or pmin>hi: pass
        lo=max(lo,pmin); hi=min(hi,pmax)
        if pmin>lo-1e-9 or True: pass
print('Pdc range from constraints:[%.4f, %.4f]'%(lo,hi))
# which branch limits at hi
for k in range(len(F0)):
    if abs(dF[k])>1e-12:
        p1=(limv[k]-F0[k])/dF[k]; p2=(-limv[k]-F0[k])/dF[k]
        m=max(p1,p2)
        if abs(m-hi)<1e-6: print('binding at max:',lim.branch_id[k], limv[k], F0[k], dF[k])
