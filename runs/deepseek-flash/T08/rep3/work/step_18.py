import pandapower as pp, numpy as np, pandas as pd
net=pp.from_json('network.json')
gen=pd.read_csv('generators.csv'); lim=pd.read_csv('limits.csv'); h=pd.read_csv('load_profile.csv')['h'].values
PT=gen.p_max_mw.sum(); L=net.load.p_mw.sum(); base=dict(zip(net.load.bus.values,net.load.p_mw.values))
inj=pd.Series(gen.p_max_mw.values,index=gen.bus.values).groupby(level=0).sum().to_dict()
lid=lim.normal_mw.values
def maxratio(Pdcs):
    worst=0
    for t in range(24):
        Pdc=Pdcs[t]; S=(h[t]*L+Pdc)/PT
        n=pp.from_json('network.json')
        n.load['scaling']=0.0; n.sgen['p_mw']=0.0; n.gen['p_mw']=0.0
        pp.create_sgens(n,list(inj.keys()),p_mw=[v*S for v in inj.values()])
        ld={b:h[t]*v for b,v in base.items()}; ld[22]=ld.get(22,0)+Pdc
        pp.create_loads(n,list(ld.keys()),p_mw=list(ld.values()))
        pp.rundcpp(n)
        f=np.concatenate([n.res_line.p_from_mw.values,n.res_trafo.p_hv_mw.values])
        worst=max(worst,np.max(np.abs(f)/lid))
    return worst
lo,hi=0.0,500.0
for _ in range(40):
    mid=(lo+hi)/2
    if maxratio([mid]*24)<=1+1e-12: lo=mid
    else: hi=mid
print("rigid max (binary, direct sim)", lo, "ratio at lo", maxratio([lo]*24))
