import pandapower as pp, numpy as np, pandas as pd, json
from scipy.optimize import linprog
from scipy.sparse.linalg import spsolve
import scipy.sparse as sp

net = pp.from_json('network.json')
gens = pd.read_csv('generators.csv')
limits = pd.read_csv('limits.csv')
h = float(pd.read_csv('load_profile.csv').h.iloc[0])
pp.rundcpp(net)
ppc = net._ppc['internal']
Bbus = ppc['Bbus'].tocsc(); Bf = ppc['Bf'].tocsc()
nbus = len(net.bus)
slack = int(net.ext_grid.bus.iloc[0])
keep = [i for i in range(nbus) if i != slack]
Bred = Bbus[keep,:][:,keep]
# PTDF: flows per unit injection at each non-slack bus
PTDF_red = np.asarray(Bf[:,keep] @ spsolve(Bred, sp.eye(len(keep)).tocsc()))
PTDF = np.zeros((Bf.shape[0], nbus))
PTDF[:,keep] = PTDF_red
# branch order: lines then trafos, matches limits order? check
lb = limits.branch_id.tolist()
order = [f'line_{i}' for i in net.line.index] + [f'trafo_{i}' for i in net.trafo.index]
assert lb == order, (lb, order)
lim = limits.normal_mw.values

# loads per bus
load = np.zeros(nbus)
for b,p in zip(net.load.bus, net.load.p_mw): load[b] += h*p
total_load = load.sum()

ng = len(gens)
C = np.zeros((nbus, ng))
for j,b in enumerate(gens.bus): C[b,j] = 1.0
e8 = np.zeros(nbus); e8[8] = 1.0

# variables x = [g (ng), Pdc]
# flows = PTDF @ (C g - load - e8 Pdc)
A_f = np.hstack([PTDF @ C, -(PTDF @ e8).reshape(-1,1)])
b_f = lim + PTDF @ load
A_ub = np.vstack([A_f, -A_f]); b_ub = np.concatenate([b_f, lim - PTDF @ load])
# balance: sum g - Pdc = total_load
A_eq = np.hstack([np.ones((1,ng)), [[-1.0]]]); b_eq = [total_load]
bounds = [(0, p) for p in gens.p_max_mw] + [(0, None)]
c = np.zeros(ng+1); c[-1] = -1.0
res = linprog(c, A_ub=A_ub, b_ub=b_ub, A_eq=A_eq, b_eq=b_eq, bounds=bounds, method='highs')
print(res.status, res.message)
Pdc = res.x[-1]; g = res.x[:ng]
print('Pdc =', Pdc, 'sum g =', g.sum(), 'total load', total_load)
flows = A_f @ res.x + PTDF @ load
print('max flow/limit ratio', np.max(np.abs(flows)/lim))
np.save('sol.npy', res.x)
for gid, val in zip(gens.gen_id, g):
    if val > 1e-6: print(gid, round(val,4))