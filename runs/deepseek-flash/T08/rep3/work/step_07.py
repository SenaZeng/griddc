import pandapower as pp, numpy as np, pandas as pd
net = pp.from_json('network.json')
gen = pd.read_csv('generators.csv')
h = pd.read_csv('load_profile.csv')['h'].values
PT = gen.p_max_mw.sum(); L = net.load.p_mw.sum()
base = dict(zip(net.load.bus.values, net.load.p_mw.values))
inj = pd.Series(gen.p_max_mw.values, index=gen.bus.values).groupby(level=0).sum().to_dict()

def run(inj_bus, load_bus):
    n = pp.from_json('network.json')
    n.load['scaling']=0.0; n.sgen['p_mw']=0.0; n.gen['p_mw']=0.0
    if inj_bus:
        pp.create_sgens(n, list(inj_bus.keys()), p_mw=list(inj_bus.values()))
    if load_bus:
        pp.create_loads(n, list(load_bus.keys()), p_mw=list(load_bus.values()))
    pp.rundcpp(n)
    return np.concatenate([n.res_line.p_from_mw.values, n.res_trafo.p_hv_mw.values])

A = run(inj, {})
B = run({}, base)
C = run({}, {22:1.0})
# test: h=1, P=500
S=(L+500)/PT
ti = {b:v*S for b,v in inj.items()}
ld = dict(base); ld[22]=ld.get(22,0)+500
direct = run(ti, ld)
pred = S*A - 1.0*B - 500*C
print("maxdiff", np.abs(direct-pred).max())
np.save('A.npy',A);np.save('B.npy',B);np.save('C.npy',C)
print("C", np.round(C,4))
