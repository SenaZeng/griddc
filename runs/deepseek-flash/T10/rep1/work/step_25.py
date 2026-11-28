script = r'''
"""T10: maximize data-center rated power P (DC power flow, rule A, flexible vs rigid)."""
import copy, json
import numpy as np, pandas as pd, pandapower as pp, scipy.sparse as sp
from scipy.optimize import linprog

# ---------- 1. DC sensitivity matrix from pandapower.rundcpp ----------
net = pp.from_json('network.json'); nb = len(net.bus)
base = copy.deepcopy(net)
base.load['p_mw'] = 0.0; base.gen['p_mw'] = 0.0; base.sgen['p_mw'] = 0.0; base.shunt['p_mw'] = 0.0
def flows(Pinj):
    n = copy.deepcopy(base)
    n.sgen = pd.DataFrame({'name': None, 'bus': np.arange(nb), 'p_mw': Pinj, 'q_mvar': 0.0,
                           'in_service': True, 'type': None, 'scaling': 1.0, 'controllable': False})
    pp.rundcpp(n)
    return np.concatenate([n.res_line.p_from_mw.values, n.res_trafo.p_hv_mw.values])
M = np.zeros((flows(np.zeros(nb)).size, nb))
for b in range(nb):
    e = np.zeros(nb); e[b] = 1.0; M[:, b] = flows(e)
np.save('M.npy', M)

# ---------- 2. flows = A*h(t) + B*x(t) ----------
g = pd.read_csv('generators.csv'); lim = pd.read_csv('limits.csv'); lp = pd.read_csv('load_profile.csv')
lims = lim.normal_mw.values; h = lp.h.values; T = len(h)
Gen = np.zeros(nb); load = np.zeros(nb)
for _, r in g.iterrows(): Gen[int(r.bus)] += r.p_max_mw
for _, r in net.load.iterrows(): load[int(r.bus)] += r.p_mw
Gt = Gen.sum(); D = load.sum()
A = M @ (Gen * D / Gt - load)
B = M @ (Gen / Gt) - M[:, 6]          # bus 6 hosts the data centre
np.save('A.npy', A); np.save('B.npy', B)

# per-hour admissible interval for x(t):  |A*h + B*x| <= lim
UB = np.where(B[:, None] > 0, (lims[:, None] - np.outer(A, h)) / np.where(B[:, None] > 0, B[:, None], 1),
              (-lims[:, None] - np.outer(A, h)) / np.where(B[:, None] > 0, 1, B[:, None]))
LB = np.where(B[:, None] > 0, (-lims[:, None] - np.outer(A, h)) / np.where(B[:, None] > 0, B[:, None], 1),
              (lims[:, None] - np.outer(A, h)) / np.where(B[:, None] > 0, 1, B[:, None]))
ub = UB.min(axis=0); lb = LB.max(axis=0)
np.save('ub.npy', ub); np.save('lb.npy', lb)

rigid = float(ub.min())               # rigid: x(t)=P for all t

# ---------- 3. LP for the flexible case ----------
iP, iD, iRV, iC, iRC = 0, 1, 1 + T, 1 + 2 * T, 1 + 3 * T
nv = 1 + 4 * T
ur, uc, uv, ubv, nr = [], [], [], [], 0
er, ec, ev, ebv, ne = [], [], [], [], 0
def addub(e, b):
    global nr
    for j, v in e: ur.append(nr); uc.append(j); uv.append(v)
    ubv.append(b); nr += 1
def addeq(e, b):
    global ne
    for j, v in e: er.append(ne); ec.append(j); ev.append(v)
    ebv.append(b); ne += 1
for t in range(T):
    addub([(iP, -0.3), (iD + t, 1.0)], 0.0)                                   # d <= 0.3P
    addub([(iP, -0.15), (iRV + t, 1.0)], 0.0)                                 # r <= 0.15P
    addub([(iP, 1.0), (iD + t, -1.0), (iRV + t, 1.0)], ub[t])                 # x = P-d+r <= ub
    addub([(iP, -1.0), (iD + t, 1.0), (iRV + t, -1.0)], -lb[t])               # x >= lb
for t in range(T):
    addeq([(iC + t, 1.0)] + ([(iC + t - 1, -1.0)] if t else []) + [(iD + t, -1.0)], 0.0)
    addeq([(iRC + t, 1.0)] + ([(iRC + t - 1, -1.0)] if t else []) + [(iRV + t, -1.0)], 0.0)
for t in range(T):
    if t >= 6: addub([(iC + t - 6, 1.0), (iRC + t, -1.0)], 0.0)               # C(t-6) <= R(t)
    addub([(iRC + t, 1.0), (iC + t, -1.0)], 0.0)                              # R(t) <= C(t)
addub([(iP, -0.001 * T)] + [(iD + t, 1.0) for t in range(T)], 0.0)            # sum d <= eps*P*T
addeq([(iRC + T - 1, 1.0), (iC + T - 1, -1.0)], 0.0)                          # R(T)=C(T)
A_ub = sp.coo_matrix((uv, (ur, uc)), shape=(nr, nv)).tocsr(); b_ub = np.array(ubv)
A_eq = sp.coo_matrix((ev, (er, ec)), shape=(ne, nv)).tocsr(); b_eq = np.array(ebv)
c = np.zeros(nv); c[iP] = -1.0
res = linprog(c, A_ub=A_ub, b_ub=b_ub, A_eq=A_eq, b_eq=b_eq, bounds=[(0, None)] * nv, method='highs')
flex = float(-res.fun)
np.save('lpsol3.npy', res.x)
json.dump({"value": round(flex, 6), "rigid_value": round(rigid, 6)}, open('answer.json', 'w'), indent=1)
print(json.load(open('answer.json')))
'''
open('solve.py','w').write(script)
print("written")
