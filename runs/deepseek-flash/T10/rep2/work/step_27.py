code = r'''
"""T10: max datacenter rated power P (flexible / rigid), DC power flow model."""
import numpy as np, pandas as pd, scipy.sparse as sp
from scipy.optimize import linprog
import pandapower as pp

# ---------- data ----------
gen = pd.read_csv('generators.csv')
lim = pd.read_csv('limits.csv')
lp  = pd.read_csv('load_profile.csv')
h   = lp.h.values.astype(float)
T   = len(h)
nb  = 24
F   = lim.normal_mw.values.astype(float)

net0 = pp.from_json('network.json')
L0   = net0.load.p_mw.values.copy()          # per load element, coefficient h=1
Lbus = np.zeros(nb)
for _, r in net0.load.iterrows():
    Lbus[int(r.bus)] += r.p_mw
Ltot = Lbus.sum()
s = np.zeros(nb)
for _, r in gen.iterrows():
    s[int(r.bus)] += r.p_max_mw
S  = s.sum()
v  = s / S                                   # generation share per bus (rule A)
w  = v - np.eye(nb)[6]                       # coefficient of (P-d+r): gen share minus DC load at bus 6
u  = Ltot * v - Lbus                         # coefficient of h

# ---------- PTDF matrix from pandapower rundcpp ----------
def build_net():
    net = pp.from_json('network.json')
    net.load['p_mw'] = 0.0
    net.gen.drop(net.gen.index, inplace=True)
    net.sgen.drop(net.sgen.index, inplace=True)
    net.shunt['p_mw'] = 0.0
    return net

H = np.zeros((len(net0.line) + len(net0.trafo), nb))
INJ = 10.0
for b in range(nb):
    net = build_net()
    pp.create_sgen(net, b, p_mw=INJ, q_mvar=0.0)
    pp.rundcpp(net)
    H[:, b] = np.concatenate([net.res_line.p_from_mw.values,
                              net.res_trafo.p_hv_mw.values]) / INJ

A = H @ u        # flow_j(t) = A_j*h(t) + B_j*(P - d + r)
B = H @ w

# per-hour bounds on g = P - d + r : Glo(t) <= g <= Gup(t)
gup = np.where(B[:, None] > 0,
               (F[:, None] - A[:, None]*h[None, :]) / B[:, None],
               (-F[:, None] - A[:, None]*h[None, :]) / B[:, None])
glo = np.where(B[:, None] > 0,
               (-F[:, None] - A[:, None]*h[None, :]) / B[:, None],
               (F[:, None] - A[:, None]*h[None, :]) / B[:, None])
Gup = gup.min(axis=0)
Glo = glo.max(axis=0)

# ---------- rigid ----------
P_rigid = float(min(Gup.min(), np.inf if Glo.max() <= 0 else Glo.max()/1.0))

# ---------- flexible: LP, variables [P, d_1..d_T, z_1..z_T], z_t = C(t)-R(t) ----------
def solve(maximize=True, Pfix=None):
    n = 1 + 2*T
    di = lambda t: t          # d_t
    zi = lambda t: T + t      # z_t
    rows, cols, vals, rhs = [], [], [], []
    r = 0
    def add(coefs, ub):
        nonlocal r
        for cc, vv in coefs:
            rows.append(r); cols.append(cc); vals.append(vv)
        rhs.append(ub); r += 1
    for t in range(1, T+1):
        c = [(zi(t), -1.0)] + ([(zi(t-1), 1.0)] if t > 1 else [])
        add(c + ([(0, 1.0)] if Pfix is None else []), Gup[t-1] - (Pfix or 0.0))
        c = [(zi(t), 1.0)] + ([(zi(t-1), -1.0)] if t > 1 else [])
        add(c + ([(0, -1.0)] if Pfix is None else []), -Glo[t-1] + (Pfix or 0.0))
        c = [(di(t), 1.0), (zi(t), -1.0)] + ([(zi(t-1), 1.0)] if t > 1 else [])
        add(c + ([(0, -0.15)] if Pfix is None else []), 0.15*(Pfix or 0.0))
        c = [(di(t), -1.0), (zi(t), 1.0)] + ([(zi(t-1), -1.0)] if t > 1 else [])
        add(c, 0.0)
        add([(di(t), 1.0)] + ([(0, -0.3)] if Pfix is None else []), 0.3*(Pfix or 0.0))
        add([(zi(t), 1.0)] + [(di(s_), -1.0) for s_ in range(max(1, t-5), t+1)], 0.0)
    add([(di(t), 1.0) for t in range(1, T+1)] + ([(0, -0.001*T)] if Pfix is None else []),
        0.001*T*(Pfix or 0.0))
    Amat = sp.coo_matrix((vals, (rows, cols)), shape=(r, n)).tocsr()
    bnds = [(0, None)] + [(0, None)]*T + [(0, None)]*T
    bnds[zi(T)] = (0.0, 0.0)
    if Pfix is None:
        cobj = np.zeros(n); cobj[0] = -1.0
        res = linprog(cobj, A_ub=Amat, b_ub=np.array(rhs), bounds=bnds, method='highs',
                      options={'primal_feasibility_tolerance': 1e-9,
                               'dual_feasibility_tolerance': 1e-9})
        return -res.fun, res.x
    res = linprog(np.zeros(n), A_ub=Amat, b_ub=np.array(rhs), bounds=bnds, method='highs')
    return res.status, res.x

P_flex, xsol = solve()
print('rigid  P =', P_rigid)
print('flex   P =', P_flex)
d = xsol[1:T+1]; z = xsol[T+1:2*T+1]
rr = d - z + np.concatenate([[0.0], z[:-1]])
print('check: sum d =', d.sum(), ' <= ', 0.001*T*P_flex)
print('check: max d/(0.3P) =', d.max()/(0.3*P_flex), ' max r/(0.15P) =', rr.max()/(0.15*P_flex))
fl = A[:, None]*h[None, :] + B[:, None]*(P_flex + rr - d)[None, :]
print('check: max |flow|/limit =', np.abs(fl/F[:, None]).max())
import json
json.dump({'value': P_flex, 'rigid_value': P_rigid}, open('answer.json','w'))
print(open('answer.json').read())
'''
open('solve.py','w').write(code)
exec(compile(code,'solve.py','exec'))
