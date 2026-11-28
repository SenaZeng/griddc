import numpy as np, pandas as pd, json
from scipy.optimize import linprog
import pandapower as pp

net = pp.from_json('network.json')
limits = pd.read_csv('limits.csv'); gens = pd.read_csv('generators.csv')
H = np.load('H.npy'); f0 = np.load('f0.npy'); conn = np.load('conn.npy')
nbus = len(net.bus); nb, ng = H.shape[0], len(gens)
branches = []
for _, r in limits.iterrows():
    kind, idx = r.branch_id.split('_'); idx = int(idx)
    f, t = (int(net.line.at[idx,'from_bus']), int(net.line.at[idx,'to_bus'])) if kind=='line' else (int(net.trafo.at[idx,'hv_bus']), int(net.trafo.at[idx,'lv_bus']))
    branches.append((kind, idx, f, t))

h = 1.0
load = np.zeros(nbus)
for _, r in net.load.iterrows():
    load[int(r.bus)] += h * r.p_mw
Ltot = load.sum()

# generator-bus incidence
A = np.zeros((nbus, ng))
for j, r in gens.iterrows():
    A[int(r.bus), j] = 1.0
pmax = gens.p_max_mw.values.astype(float)

N = limits.normal_mw.values.astype(float)
E = limits.emergency_mw.values.astype(float)

# variables x = [g (ng), d]
HA = H @ A            # nb x ng
Hd = H[:, 1]          # nb
Hload = H @ load      # nb

rows, rhs = [], []
# base: |HA g - Hd d - Hload| <= N
rows.append(np.hstack([HA, -Hd[:,None]])); rhs.append(N + Hload)
rows.append(np.hstack([-HA, Hd[:,None]])); rhs.append(N - Hload)

# contingencies
for k in range(nb):
    if not conn[k]: continue
    i, j = branches[k][2], branches[k][3]
    dk = H[:, i] - H[:, j]
    lam = dk / (1 - dk[k])
    for l in range(nb):
        if l == k: continue
        M = H[l] + lam[l] * H[k]
        MA = M @ A; Md = M[1]; Mload = M @ load
        row = np.concatenate([MA, [-Md]])
        rows.append(row[None,:]); rhs.append(np.array([E[l] + Mload]))
        rows.append(-row[None,:]); rhs.append(np.array([E[l] - Mload]))

Aub = np.vstack(rows); bub = np.concatenate(rhs)
Aeq = np.hstack([np.ones((1,ng)), [[-1.0]]]); beq = np.array([Ltot])
c = np.concatenate([np.zeros(ng), [-1.0]])
bounds = [(0, p) for p in pmax] + [(0, None)]
res = linprog(c, A_ub=Aub, b_ub=bub, A_eq=Aeq, b_eq=beq, bounds=bounds, method='highs')
print(res.status, res.message)
d = res.x[-1]; g = res.x[:-1]
print("max data center MW:", d)
print("total gen:", g.sum(), "load+d:", Ltot+d)
np.save('sol.npy', res.x)
dispatch = {r.gen_id: float(g[j]) for j, r in gens.iterrows()}
print(dispatch)