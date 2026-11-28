import pandapower as pp, pandas as pd, numpy as np, json

net = pp.from_json('network.json')
gen = pd.read_csv('generators.csv')
lim = pd.read_csv('limits.csv')
L = net.load.p_mw.sum()
Ptot = gen.p_max_mw.sum()
pmax_bus = gen.groupby('bus').p_max_mw.sum()
print("L", L, "Ptot", Ptot, "L+D max?", Ptot-L)

def build(D):
    n = pp.from_json('network.json')
    n.load.drop(n.load.index, inplace=True)
    n.sgen.drop(n.sgen.index, inplace=True)
    n.gen.drop(n.gen.index, inplace=True)
    buses = n.bus.index
    inj = {}
    for b in buses:
        inj[b] = 0.0
    for b,p in net.load.groupby('bus').p_mw.sum().items():
        inj[b] -= p
    for b,p in pmax_bus.items():
        inj[b] += p*(L+D)/Ptot
    inj[8] -= D
    data=[]
    for b,v in inj.items():
        if abs(v)>1e-12:
            data.append({'bus':b,'p_mw':-v})
    if data:
        pp.create_sgens(n, pd.DataFrame(data))
    pp.rundcpp(n)
    return n

n0 = build(0.0)
print("ext p (D=0)", n0.res_ext_grid.p_mw.values, "sum inj", )
f0 = pd.concat([n0.res_line.p_from_mw, n0.res_trafo.p_hv_mw])
n1 = build(1.0)
f1 = pd.concat([n1.res_line.p_from_mw, n1.res_trafo.p_hv_mw]) - f0
print("ext p D=1", n1.res_ext_grid.p_mw.values)
ids = list(net.line.index) and None
print(pd.DataFrame({'f0':f0.values,'f1':f1.values})[:40])