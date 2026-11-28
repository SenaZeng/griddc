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
t=3; P=77.776875
S=(h[t]*L+P)/PT
ti={b:v*S for b,v in inj.items()}
ld=dict(base); ld[22]=ld.get(22,0)+P
f,n=run(ti,ld)
pred=S*A+h[t]*B+P*C
d=np.abs(f-pred)
print("maxdiff",d.max(), np.argsort(-d)[:5])
print("ext_grid", n.res_ext_grid.p_mw.values)
i=np.argmax(np.abs(f)/lid)
print("worst branch", lim.branch_id[i], f[i], lid[i])
print(pd.DataFrame({'f':f[:12],'pred':pred[:12],'lim':lid[:12]},index=lim.branch_id[:12]))
