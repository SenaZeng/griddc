import pandapower as pp, numpy as np, pandas as pd, pickle
A=pickle.load(open('A.pkl','rb'))
net0=pp.from_json('network.json'); gen=pd.read_csv('generators.csv'); lim=pd.read_csv('limits.csv')
prof=pd.read_csv('load_profile.csv')
loads=net0.load[['bus','p_mw']].copy(); Ltot0=loads.p_mw.sum(); Gtot=gen.p_max_mw.sum()
pmax_bus=np.zeros(24)
for _,g in gen.iterrows(): pmax_bus[int(g.bus)]+=g.p_max_mw
u = pmax_bus/Gtot; u[22]-=1.0
c = A@u
def base(h):
    p=-h*loads.p_mw.values*(np.arange(0,1,0))  # placeholder
def basevec(h):
    p=np.zeros(24)
    p += h*Ltot0/Gtot*pmax_bus
    for _,l in loads.iterrows(): p[int(l.bus)]-=h*l.p_mw
    return p
limits = lim.normal_mw.values
print('limits',limits)
print('c range',c.min(),c.max())
rigid=[]
for _,row in prof.iterrows():
    h=row.h
    a=A@basevec(h)
    ub=np.inf
    for l in range(38):
        L=limits[l]
        if abs(c[l])<1e-12:
            if abs(a[l])>L: ub=-np.inf
        else:
            ub=min(ub,(L-a[l])/c[l] if c[l]>0 else (-L-a[l])/c[l])
    rigid.append((row.hour,h,ub))
print(rigid)
print('rigid_value',min(r[2] for r in rigid))
pickle.dump({'A':A,'c':c,'limits':limits,'pmax_bus':pmax_bus,'loads':loads,'Ltot0':Ltot0,'Gtot':Gtot},open('model.pkl','wb'))
