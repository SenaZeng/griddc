import pandapower as pp, numpy as np, pandas as pd, json
from scipy.optimize import linprog
net = pp.from_json('network.json')
gen = pd.read_csv('generators.csv'); lim=pd.read_csv('limits.csv'); h=pd.read_csv('load_profile.csv')['h'].values
PT=gen.p_max_mw.sum(); L=net.load.p_mw.sum(); base=dict(zip(net.load.bus.values, net.load.p_mw.values))
inj = pd.Series(gen.p_max_mw.values, index=gen.bus.values).groupby(level=0).sum().to_dict()
def run(inj_bus, load_bus):
    n = pp.from_json('network.json')
    n.load['scaling']=0.0; n.sgen['p_mw']=0.0; n.gen['p_mw']=0.0
    if inj_bus: pp.create_sgens(n, list(inj_bus.keys()), p_mw=list(inj_bus.values()))
    if load_bus: pp.create_loads(n, list(load_bus.keys()), p_mw=list(load_bus.values()))
    pp.rundcpp(n)
    return np.concatenate([n.res_line.p_from_mw.values, n.res_trafo.p_hv_mw.values])
A=run(inj,{}); B=run({},base); C=run({},{22:1.0})
lid = lim.normal_mw.values
# verify against direct run at h=1,P=500
S=(L+500)/PT
ti={b:v*S for b,v in inj.items()}; ld=dict(base); ld[22]=ld.get(22,0)+500
direct=run(ti,ld); pred=S*A+1.0*B+500*C
print("verify maxdiff", np.abs(direct-pred).max())
np.save('A.npy',A);np.save('B.npy',B);np.save('C.npy',C)
g = A/PT + C
e = np.array([h[t]*(L*A/PT + B) for t in range(24)])  # (24, nb)
print("g", np.round(g,5))
print("e range", e.min(), e.max())
# rigid: bounds on P per hour/branch
lo=-np.inf; hi=np.inf
for t in range(24):
    for i in range(len(lid)):
        gi=g[i]
        if gi>1e-12:
            hi=min(hi,(lid[i]-e[t,i])/gi); lo=max(lo,(-lid[i]-e[t,i])/gi)
        elif gi<-1e-12:
            lo=max(lo,(lid[i]-e[t,i])/gi); hi=min(hi,(-lid[i]-e[t,i])/gi)
        else:
            assert abs(e[t,i])<=lid[i]+1e-9, (t,i,e[t,i],lid[i])
print("rigid interval", lo, hi)
