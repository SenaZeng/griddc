import numpy as np, pandas as pd, pandapower as pp, networkx as nx
from pypower.makeBdc import makeBdc
from pypower.idx_brch import F_BUS, T_BUS, BR_X, TAP, SHIFT, BR_STATUS
from pypower.idx_bus import BUS_I, PD

net = pp.from_json('network.json')
gens = pd.read_csv('generators.csv')
lim = pd.read_csv('limits.csv')
h = float(pd.read_csv('load_profile.csv').h.iloc[0])

# bus loads
nb = len(net.bus)
load = np.zeros(nb)
for _, r in net.load.iterrows():
    if r.in_service: load[int(r.bus)] += r.p_mw * r.scaling * h
L = load.sum()
pmax_bus = np.zeros(nb)
for _, r in gens.iterrows(): pmax_bus[int(r.bus)] += r.p_max_mw
S = pmax_bus.sum()
print('L=',L,'S=',S)

# get ppc via a rundcpp run (injections arbitrary for structure)
pp.rundcpp(net)
ppc = net._ppc
base = ppc['baseMVA']
bus_order = ppc['bus'][:,0].astype(int)
pos = {b:i for i,b in enumerate(bus_order)}
branch = ppc['branch']
print('nbranch ppc', branch.shape[0], 'lines', len(net.line), 'trafos', len(net.trafo))
# check ppc branch order matches line then trafo
for k,(_,r) in enumerate(net.line.iterrows()):
    assert branch[k,F_BUS]==pos[int(r.from_bus)] and branch[k,T_BUS]==pos[int(r.to_bus)], k
for j,(_,r) in net.trafo.iterrows():
    k = len(net.line)+j
    assert branch[k,F_BUS]==pos[int(r.hv_bus)] and branch[k,T_BUS]==pos[int(r.lv_bus)], k

branch_ids = [f'line_{i}' for i in net.line.index] + [f'trafo_{i}' for i in net.trafo.index]
nbrc = len(branch_ids)

def flows(inj_mw, outage=None):
    br = branch.copy()
    if outage is not None: br[outage, BR_STATUS] = 0
    Bbus, Bf, Pbusinj, Pfinj = makeBdc(base, br)
    # remove slack (first ref bus)
    ref = np.where(ppc['bus'][:,1]==3)[0][0]
    keep = [i for i in range(len(bus_order)) if i!=ref]
    P = (inj_mw/base)[keep] - Pbusinj[keep]
    theta = np.zeros(len(bus_order))
    theta[keep] = np.linalg.solve(Bbus[np.ix_(keep,keep)], P)
    return (Bf @ theta + Pfinj) * base

def connected(outage):
    g = nx.Graph(); g.add_nodes_from(range(len(bus_order)))
    for k in range(nbrc):
        if k==outage or branch[k,BR_STATUS]==0: continue
        g.add_edge(int(branch[k,F_BUS]), int(branch[k,T_BUS]))
    return nx.is_connected(g)

# injection linear in Pdc: inj = inj0 + Pdc*d
inj0 = pmax_bus*(L/S) - load
d = pmax_bus/S
d[2] -= 1.0
assert abs(inj0.sum())<1e-9 and abs(d.sum())<1e-9

scenarios = [(None, 'normal')] + [(k, branch_ids[k]) for k in range(nbrc) if connected(k)]
excluded = [branch_ids[k] for k in range(nbrc) if not connected(k)]
print('excluded outages:', excluded)

records = []
for out, name in scenarios:
    f0 = flows(inj0, out); f1 = flows(inj0+d, out)
    s = f1-f0
    for m in range(nbrc):
        if m==out: continue
        limit = lim.normal_mw.iloc[m] if out is None else lim.emergency_mw.iloc[m]
        records.append((branch_ids[m], name if out is not None else None, f0[m], s[m], limit))

df = pd.DataFrame(records, columns=['branch','outage','f0','s','limit'])
# feasible Pdc interval
lo, hi = 0.0, S-L  # generation adequacy upper
binding = []
for _,r in df.iterrows():
    for sign in (1,-1):
        a = sign*r.s; b = sign*r.f0 - r.limit  # a*Pdc + b <= 0
        if a > 1e-12: hi = min(hi, -b/a)
        elif a < -1e-12: lo = max(lo, -b/a)
print('lo,hi=',lo,hi)
Pdc = hi
df['f'] = df.f0 + df.s*Pdc
df['ratio'] = df.f.abs()/df.limit
top = df.sort_values('ratio',ascending=False).head(15)
print(top.to_string())
print('Pdc max =', Pdc, 'gen ratio =', (L+Pdc)/S)
df.to_csv('constraints_check.csv', index=False)
import json
json.dump({'Pdc':Pdc,'L':L,'S':S}, open('solve_meta.json','w'))