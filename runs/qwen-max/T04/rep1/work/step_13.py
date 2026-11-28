script = '''
import numpy as np, pandas as pd, json, networkx as nx
from scipy.optimize import linprog
import pandapower as pp
from pandapower.pd2ppc import _pd2ppc
from pandapower.pypower.makeBdc import makeBdc
from pandapower.auxiliary import _init_rundcpp_options

net = pp.from_json('network.json')
gens = pd.read_csv('generators.csv'); lim = pd.read_csv('limits.csv')
h = float(pd.read_csv('load_profile.csv').h.iloc[0])
nb = len(net.bus); nbrc = len(lim); ng = len(gens); dc_bus = 1

# --- DC model identical to pandapower rundcpp ---
_init_rundcpp_options(net, trafo_model='t', trafo_loading='current', recycle=None,
                      check_connectivity=True, switch_rx_ratio=2, trafo3w_losses='hv')
ppc, ppci = _pd2ppc(net)
Bbus, Bf, Pbusinj, Pfinj, Cft = makeBdc(ppci['bus'], ppci['branch'])
assert abs(Pbusinj).max() < 1e-12 and abs(Pfinj).max() < 1e-12
inv = np.argsort(net._pd2ppc_lookups['bus'])
fbus = inv[ppci['branch'][:,0].astype(int)]; tbus = inv[ppci['branch'][:,1].astype(int)]
Bbus = Bbus.toarray(); Bf = Bf.toarray()
slack = 12
keep = [i for i in range(nb) if i != slack]
PTDF = np.zeros((nbrc, nb))
PTDF[:,keep] = Bf[:,keep] @ np.linalg.inv(Bbus[np.ix_(keep,keep)])

load = np.zeros(nb)
for b,p in net.load.groupby('bus').p_mw.sum().items(): load[int(b)] += p
load *= h
Pload = load.sum()

Ag = np.zeros((nb, ng))
for i,b in enumerate(gens.bus): Ag[int(b), i] = 1.0
e1 = np.zeros(nb); e1[dc_bus] = 1.0
M = np.hstack([Ag, -e1[:,None]])
F = PTDF @ M; f0 = -PTDF @ load
normal = lim.normal_mw.values; emerg = lim.emergency_mw.values

A_ub = [F, -F]; b_ub = [normal - f0, normal + f0]
contingencies = []
for k in range(nbrc):
    Gk = nx.Graph(); Gk.add_nodes_from(range(nb))
    for j in range(nbrc):
        if j != k: Gk.add_edge(int(fbus[j]), int(tbus[j]))
    if not nx.is_connected(Gk):
        continue  # islanding outage excluded
    contingencies.append(k)
    hk = PTDF[:, fbus[k]] - PTDF[:, tbus[k]]
    lodf = hk / (1 - hk[k])
    rows = [l for l in range(nbrc) if l != k]
    Fk = F[rows,:] + np.outer(lodf[rows], F[k,:])
    ck = f0[rows] + lodf[rows]*f0[k]
    A_ub += [Fk, -Fk]; b_ub += [emerg[rows]-ck, emerg[rows]+ck]
A_ub = np.vstack(A_ub); b_ub = np.concatenate(b_ub)
A_eq = np.hstack([np.ones((1,ng)), [[-1.0]]]); b_eq = [Pload]
bounds = [(0, p) for p in gens.p_max_mw.values] + [(0, None)]

c = np.zeros(ng+1); c[-1] = -1.0
res = linprog(c, A_ub=A_ub, b_ub=b_ub, A_eq=A_eq, b_eq=b_eq, bounds=bounds, method='highs')
assert res.success
d_opt = res.x[-1]
print('LP optimum DC power:', d_opt)

# tiny back-off for strict numerical feasibility
d_fix = d_opt - 1e-4
bounds2 = bounds[:-1] + [(d_fix, d_fix)]
res2 = linprog(np.zeros(ng+1), A_ub=A_ub, b_ub=b_ub, A_eq=A_eq, b_eq=b_eq,
               bounds=bounds2, method='highs')
assert res2.success
g = res2.x[:-1]; d = res2.x[-1]

# --- independent verification with pandapower rundcpp ---
def build_net():
    n = pp.from_json('network.json')
    gmap = dict(zip(gens.gen_id, g))
    n.gen.p_mw = [gmap[f'gen_{i}'] for i in n.gen.index]
    n.sgen.p_mw = [gmap[f'sgen_{i}'] for i in n.sgen.index]
    pp.create_load(n, bus=dc_bus, p_mw=d, q_mvar=0.0)
    return n
def flows(n):
    return np.concatenate([n.res_line.p_from_mw.values, n.res_trafo.p_hv_mw.values])

n = build_net(); pp.rundcpp(n)
assert abs(n.res_ext_grid.p_mw.iloc[0] - dict(zip(gens.gen_id,g))['ext_grid_0']) < 1e-6
fb = flows(n)
assert np.all(np.abs(fb) <= normal + 1e-7)
worst = -1e9
for k in contingencies:
    n = build_net()
    if k < len(n.line): n.line.at[k,'in_service'] = False
    else: n.trafo.at[k-len(n.line),'in_service'] = False
    pp.rundcpp(n)
    fk = flows(n)
    for l in range(nbrc):
        if l != k: worst = max(worst, abs(fk[l]) - emerg[l])
assert worst < 1e-7, worst
print('verification OK; worst N-1 margin violation:', worst)
assert np.all(g >= -1e-9) and np.all(g <= gens.p_max_mw.values + 1e-9)
assert abs(g.sum() - (Pload + d)) < 1e-7

ans = {"value": float(d), "dispatch": {gid: float(max(v,0.0)) for gid,v in zip(gens.gen_id, g)}}
with open('answer.json','w') as fp: json.dump(ans, fp, indent=1)
print('answer written, value =', d)
'''
open('solve.py','w').write(script)
import subprocess
r = subprocess.run(['python','solve.py'], capture_output=True, text=True)
print(r.stdout); print(r.stderr)