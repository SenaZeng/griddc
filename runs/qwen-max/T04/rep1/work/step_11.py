import numpy as np, pandas as pd, json, networkx as nx
from scipy.optimize import linprog
import pandapower as pp

net = pp.from_json('network.json')
gens = pd.read_csv('generators.csv'); lim = pd.read_csv('limits.csv')
h = float(pd.read_csv('load_profile.csv').h.iloc[0])
PTDF = np.load('PTDF.npy'); fbus = np.load('fbus.npy'); tbus = np.load('tbus.npy')
nb = len(net.bus); nbrc = len(lim); ng = len(gens)
dc_bus = 1

load = np.zeros(nb)
for b,p in net.load.groupby('bus').p_mw.sum().items(): load[int(b)] += p
load *= h
Pload = load.sum()
print('total background load', Pload, 'total gen cap', gens.p_max_mw.sum())

Ag = np.zeros((nb, ng))
for i,(b,) in enumerate(zip(gens.bus)): Ag[int(b), i] = 1.0
e1 = np.zeros(nb); e1[dc_bus] = 1.0

# P(x) = M @ x - load, x=[g,d]
M = np.hstack([Ag, -e1[:,None]])
F = PTDF @ M          # flows linear part
f0 = -PTDF @ load     # constant part

normal = lim.normal_mw.values; emerg = lim.emergency_mw.values

A_ub = []; b_ub = []
# normal
A_ub += [F, -F]; b_ub += [normal - f0, normal + f0]

G = nx.Graph()
G.add_nodes_from(range(nb))
for k in range(nbrc): G.add_edge(int(fbus[k]), int(tbus[k]), key=k)

lodf_all = {}
skipped = []
for k in range(nbrc):
    Gk = nx.MultiGraph()
    Gk.add_nodes_from(range(nb))
    for j in range(nbrc):
        if j!=k: Gk.add_edge(int(fbus[j]), int(tbus[j]))
    if not nx.is_connected(Gk):
        skipped.append(lim.branch_id[k]); continue
    hk = PTDF[:, fbus[k]] - PTDF[:, tbus[k]]
    den = 1 - hk[k]
    assert abs(den) > 1e-8
    lodf = hk/den
    # rows l != k: |F_l + lodf_l*F_k| <= emerg_l - (f0_l + lodf_l*f0_k)
    rows = [l for l in range(nbrc) if l!=k]
    Fk = F[rows,:] + np.outer(lodf[rows], F[k,:])
    ck = f0[rows] + lodf[rows]*f0[k]
    A_ub += [Fk, -Fk]; b_ub += [emerg[rows]-ck, emerg[rows]+ck]
print('skipped islanding outages:', skipped)

A_ub = np.vstack(A_ub); b_ub = np.concatenate(b_ub)
A_eq = np.hstack([np.ones((1,ng)), [[-1.0]]]); b_eq = [Pload]
c = np.zeros(ng+1); c[-1] = -1.0
bounds = [(0, p) for p in gens.p_max_mw.values] + [(0, None)]
res = linprog(c, A_ub=A_ub, b_ub=b_ub, A_eq=A_eq, b_eq=b_eq, bounds=bounds, method='highs')
print(res.status, res.message)
d = res.x[-1]; g = res.x[:-1]
print('max DC power:', d)
np.save('sol.npy', res.x)
for gid, val in zip(gens.gen_id, g):
    if val > 1e-6: print(gid, round(val,4))