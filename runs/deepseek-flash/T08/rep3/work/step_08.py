import pandapower as pp, numpy as np, pandas as pd
net = pp.from_json('network.json')
gen = pd.read_csv('generators.csv')
PT=gen.p_max_mw.sum(); L=net.load.p_mw.sum()
base = dict(zip(net.load.bus.values, net.load.p_mw.values))
inj = pd.Series(gen.p_max_mw.values, index=gen.bus.values).groupby(level=0).sum().to_dict()
print(inj)

def run(inj_bus, load_bus):
    n = pp.from_json('network.json')
    n.load['scaling']=0.0; n.sgen['p_mw']=0.0; n.gen['p_mw']=0.0
    if inj_bus:
        pp.create_sgens(n, list(inj_bus.keys()), p_mw=list(inj_bus.values()))
    if load_bus:
        pp.create_loads(n, list(load_bus.keys()), p_mw=list(load_bus.values()))
    pp.rundcpp(n)
    return np.concatenate([n.res_line.p_from_mw.values, n.res_trafo.p_hv_mw.values]), n

f, n = run(inj, base)
print(np.round(f,2))
# check ppc balance
print("ext_grid res", n.res_ext_grid)
print("res_bus p sums", n.res_bus.p.sum())
