import pandapower as pp, numpy as np, pandas as pd
net=pp.from_json('network.json')
gen=pd.read_csv('generators.csv'); lim=pd.read_csv('limits.csv'); h=pd.read_csv('load_profile.csv')['h'].values
PT=gen.p_max_mw.sum(); L=net.load.p_mw.sum(); base=dict(zip(net.load.bus.values,net.load.p_mw.values))
inj=pd.Series(gen.p_max_mw.values,index=gen.bus.values).groupby(level=0).sum().to_dict()
lid=lim.normal_mw.values
A=np.load('A.npy');B=np.load('B.npy');C=np.load('C.npy')
def run(inj_bus, load_bus):
    n=pp.from_json('network.json')
    n.load['scaling']=0.0; n.sgen['p_mw']=0.0; n.gen['p_mw']=0.0
    if inj_bus: pp.create_sgens(n,list(inj_bus.keys()),p_mw=list(inj_bus.values()))
    if load_bus: pp.create_loads(n,list(load_bus.keys()),p_mw=list(load_bus.values()))
    pp.rundcpp(n)
    return np.concatenate([n.res_line.p_from_mw.values,n.res_trafo.p_hv_mw.values]), n
def check(Pdcs, tag):
    worst=0
    for t in range(24):
        Pdc=Pdcs[t]
        S=(h[t]*L+Pdc)/PT
        ti={b:v*S for b,v in inj.items()}
        ld={b:h[t]*v for b,v in base.items()}; ld[22]=ld.get(22,0)+Pdc
        f,n=run(ti,ld)
        assert abs(n.res_ext_grid.p_mw.values[0])<1e-6, n.res_ext_grid.p_mw.values
        ratio=np.max(np.abs(f)/lid); worst=max(worst,ratio)
        pred=((h[t]*L+Pdc)/PT)*A+h[t]*B+Pdc*C
        assert np.abs(f-pred).max()<1e-6, np.abs(f-pred).max()
        if ratio>1+1e-9: print(tag,"hour",t+1,"ratio",ratio, lim.branch_id[int(np.argmax(np.abs(f)/lid))])
    print(tag,"worst",worst)
Pr=77.77687500000171
check([Pr]*24,"rigid")
sol=np.load('sol.npy'); P=sol[0]; d=sol[1:25]; r=sol[25:49]
check(list(P-d+r),"flex")
