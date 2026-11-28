script = '''"""T04: max data-center power at bus 1 under preventive N-1 (DC, pandapower rundcpp model).
Method: empirical PTDF via rundcpp unit injections -> LODF contingencies -> LP (scipy HiGHS).
"""
import numpy as np, pandas as pd, json, networkx as nx
import pandapower as pp
from scipy.optimize import linprog

net = pp.from_json('network.json')
limits = pd.read_csv('limits.csv')
gens = pd.read_csv('generators.csv')
h = float(pd.read_csv('load_profile.csv').h.iloc[0])
task = json.load(open('task.json'))
dc_bus = task['bus']
nbus = len(net.bus)

branches = []
for _, r in limits.iterrows():
    kind, idx = r.branch_id.split('_'); idx = int(idx)
    if kind == 'line':
        f, t = int(net.line.at[idx,'from_bus']), int(net.line.at[idx,'to_bus'])
    else:
        f, t = int(net.trafo.at[idx,'hv_bus']), int(net.trafo.at[idx,'lv_bus'])
    branches.append((kind, idx, f, t))
nb = len(branches); ng = len(gens)

def get_flows(n):
    return np.concatenate([n.res_line.p_from_mw.values, n.res_trafo.p_hv_mw.values])

# --- empirical PTDF (consistent with rundcpp linearization) ---
net0 = pp.from_json('network.json')
net0.load.loc[:, ['p_mw','q_mvar']] = 0.0
net0.gen.loc[:, 'p_mw'] = 0.0
net0.sgen.loc[:, ['p_mw','q_mvar']] = 0.0
net0.shunt.loc[:, 'q_mvar'] = 0.0
pp.rundcpp(net0)
f0 = get_flows(net0)
H = np.zeros((nb, nbus))
tmp = pp.create_sgen(net0, bus=0, p_mw=1.0)
for b in range(nbus):
    net0.sgen.at[tmp, 'bus'] = b
    pp.rundcpp(net0)
    H[:, b] = get_flows(net0) - f0

# --- connectivity of each N-1 case ---
conn = []
for k in range(nb):
    G = nx.MultiGraph(); G.add_nodes_from(range(nbus))
    for j, (_, _, f, t) in enumerate(branches):
        if j != k: G.add_edge(f, t)
    conn.append(nx.is_connected(G))

# --- loads, generator incidence ---
load = np.zeros(nbus)
for _, r in net.load.iterrows():
    load[int(r.bus)] += h * r.p_mw
Ltot = load.sum()
A = np.zeros((nbus, ng))
for j, r in gens.iterrows():
    A[int(r.bus), j] = 1.0
pmax = gens.p_max_mw.values.astype(float)
N = limits.normal_mw.values.astype(float)
E = limits.emergency_mw.values.astype(float)

# --- LP: x = [g, d], maximize d ---
HA = H @ A; Hd = H[:, dc_bus]; Hload = H @ load
rows = [np.hstack([HA, -Hd[:,None]]), np.hstack([-HA, Hd[:,None]])]
rhs = [N + Hload - f0, N - Hload + f0]
for k in range(nb):
    if not conn[k]: continue
    i, j = branches[k][2], branches[k][3]
    dk = H[:, i] - H[:, j]
    lam = dk / (1 - dk[k])
    for l in range(nb):
        if l == k: continue
        M = H[l] + lam[l] * H[k]
        o = f0[l] + lam[l] * f0[k]
        row = np.concatenate([M @ A, [-M[dc_bus]]])
        rows += [row[None,:], -row[None,:]]
        rhs += [np.array([E[l] + M @ load - o]), np.array([E[l] - M @ load + o])]
Aub = np.vstack(rows); bub = np.concatenate(rhs)
Aeq = np.hstack([np.ones((1,ng)), [[-1.0]]]); beq = np.array([Ltot])
c = np.concatenate([np.zeros(ng), [-1.0]])
bounds = [(0, p) for p in pmax] + [(0, None)]
res = linprog(c, A_ub=Aub, b_ub=bub, A_eq=Aeq, b_eq=beq, bounds=bounds, method='highs')
assert res.status == 0, res.message
g = res.x[:-1]; d = res.x[-1]

# --- verification with rundcpp: base and all connected N-1 ---
def build():
    n = pp.from_json('network.json')
    n.load.p_mw *= h
    n.gen.loc[:,'p_mw'] = 0.0
    n.sgen.loc[:,['p_mw','q_mvar']] = 0.0
    for j, r in gens.iterrows():
        kind, idx = r.gen_id.rsplit('_', 1); idx = int(idx)
        if kind == 'gen': n.gen.at[idx,'p_mw'] = g[j]
        elif kind == 'sgen': n.sgen.at[idx,'p_mw'] = g[j]
    pp.create_load(n, bus=dc_bus, p_mw=d, q_mvar=0.0)
    return n

nb_net = build(); pp.rundcpp(nb_net)
assert np.max(np.abs(get_flows(nb_net)) - N) < 1e-6
for k in range(nb):
    if not conn[k]: continue
    n = build()
    kind, idx = branches[k][0], branches[k][1]
    if kind == 'line': n.line.at[idx,'in_service'] = False
    else: n.trafo.at[idx,'in_service'] = False
    pp.rundcpp(n)
    fc = get_flows(n); mask = np.arange(nb) != k
    assert np.max(np.abs(fc[mask]) - E[mask]) < 1e-6
assert abs(g.sum() - (Ltot + d)) < 1e-6
assert np.all(g >= -1e-9) and np.all(g <= pmax + 1e-9)

ans = {"value": float(d), "dispatch": {r.gen_id: float(g[j]) for j, r in gens.iterrows()}}
json.dump(ans, open('answer.json','w'), indent=1)
print("max data center MW =", d)
print("verified base + all connected N-1 cases with rundcpp")
'''
open('solve.py','w').write(script)
import subprocess
r = subprocess.run(['python','solve.py'], capture_output=True, text=True)
print(r.stdout, r.stderr)
print(open('answer.json').read())