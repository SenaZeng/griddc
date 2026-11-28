import json
json.dump({"value": round(246.2299748454243, 2)}, open('answer.json','w'))
print(open('answer.json').read())

# save solution script
src = '''"""T01: max datacenter load at bus 8 (DC power flow, generation rule A).

Method: linear DC model -> flows(D) = f0 + D*f1 (pandapower rundcpp, injections
injected via sgens with all loads/gens removed).  Each unit g injects
Pmax_g*(L+D)/sum(Pmax); the datacenter is an extra load D at bus 8.
Find largest D with |flow| <= normal limit for every branch and D >= 0.
"""
import pandapower as pp, pandas as pd, numpy as np, json

net = pp.from_json('network.json')
gen = pd.read_csv('generators.csv')
lim = pd.read_csv('limits.csv')
L = net.load.p_mw.sum()          # background load (h = 1)
Ptot = gen.p_max_mw.sum()        # all units in generators.csv
pmax_bus = gen.groupby('bus').p_max_mw.sum()
limit = lim.set_index('branch_id').normal_mw

def flows(D):
    n = pp.from_json('network.json')
    n.load.drop(n.load.index, inplace=True)
    n.sgen.drop(n.sgen.index, inplace=True)
    n.gen.drop(n.gen.index, inplace=True)
    inj = {b: 0.0 for b in n.bus.index}
    for b, p in net.load.groupby('bus').p_mw.sum().items():
        inj[b] -= p
    for b, p in pmax_bus.items():
        inj[b] += p * (L + D) / Ptot
    inj[8] -= D
    for b, v in inj.items():
        if abs(v) > 1e-12:
            pp.create_sgen(n, b, -v)     # sgen p = -injection
    pp.rundcpp(n)
    labels = [f"line_{i}" for i in n.line.index] + [f"trafo_{i}" for i in n.trafo.index]
    f = np.concatenate([n.res_line.p_from_mw.values, n.res_trafo.p_hv_mw.values])
    return labels, f, n

labels, f0, n0 = flows(0.0)
_, f1, _ = flows(1.0)
slope = f1 - f0
Dmax = np.inf
for lab, a, s in zip(labels, f0, slope):
    for bound, sign in ((limit[lab], 1), (-limit[lab], -1)):
        pass
    # a + D*s <= L and -(a + D*s) <= L
    for rhs in (limit[lab], -limit[lab]):
        if abs(s) > 1e-12:
            d = (rhs - a) / s
            if d > 0:
                Dmax = min(Dmax, d)
Dmax = min(Dmax, Ptot - L)   # generation must stay within Pmax -> L+D <= sum Pmax
print("max datacenter power =", Dmax)
json.dump({"value": round(Dmax, 2)}, open('answer.json', 'w'))
'''
open('solve.py','w').write(src)
print('ok')