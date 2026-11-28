import pandapower as pp, numpy as np, pandas as pd
net=pp.from_json('network.json')
gen=pd.read_csv('generators.csv'); lim=pd.read_csv('limits.csv'); h=pd.read_csv('load_profile.csv')['h'].values
PT=gen.p_max_mw.sum(); L=net.load.p_mw.sum(); base=dict(zip(net.load.bus.values,net.load.p_mw.values))
inj=pd.Series(gen.p_max_mw.values,index=gen.bus.values).groupby(level=0).sum().to_dict()
lid=lim.normal_mw.values
sol=np.load('sol.npy'); T=24; P=sol[0]; d=sol[1:1+T]; r=sol[1+T:]
def run(inj_bus, load_bus):
    n=pp.from_json('network.json')
    n.load['scaling']=0.0; n.sgen['p_mw']=0.0; n.gen['p_mw']=0.0
    if inj_bus: pp.create_sgens(n,list(inj_bus.keys()),p_mw=list(inj_bus.values()))
    if load_bus: pp.create_loads(n,list(load_bus.keys()),p_mw=list(load_bus.values()))
    pp.rundcpp(n)
    return np.concatenate([n.res_line.p_from_mw.values,n.res_trafo.p_hv_mw.values])
worst=0
for t in range(T):
    Pdc=P-d[t]+r[t]
    S=(h[t]*L+Pdc)/PT
    ti={b:v*S for b,v in inj.items()}
    ld=dict(base); ld[22]=ld.get(22,0)+Pdc
    f=run(ti,ld)
    ratio=np.max(np.abs(f)/lid)
    worst=max(worst,ratio)
    if ratio>1.0001: print(t+1,ratio)
print("worst ratio",worst)
# rigid check
Pr=77.77687500000171
worst=0
for t in range(T):
    S=(h[t]*L+Pr)/PT
    ti={b:v*S for b,v in inj.items()}
    ld=dict(base); ld[22]=ld.get(22,0)+Pr
    f=run(ti,ld); ratio=np.max(np.abs(f)/lid); worst=max(worst,ratio)
    if ratio>1.000001: print("R",t+1,ratio)
print("rigid worst",worst)
