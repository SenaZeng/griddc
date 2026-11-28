import json
import numpy as np
import pandas as pd
import pandapower as pp
from scipy.optimize import linprog
from scipy.sparse import coo_matrix
from pandapower.pd2ppc import _pd2ppc
from pandapower.pypower.makeBdc import makeBdc

# ---- read data ----
net = pp.from_json('network.json')
gen_df = pd.read_csv('generators.csv').set_index('gen_id')
limits = pd.read_csv('limits.csv')
h = pd.read_csv('load_profile.csv')['h'].values.astype(float)
T = len(h)
nb = len(net.bus)
Gtot = gen_df.p_max_mw.sum()

load_by_bus = net.load.groupby('bus').p_mw.sum()
cap_by_bus = gen_df.groupby('bus').p_max_mw.sum()
L = np.array([load_by_bus.get(b, 0.0) for b in range(nb)], dtype=float)
G = np.array([cap_by_bus.get(b, 0.0) for b in range(nb)], dtype=float)
B0 = L.sum()

# ---- build DC PTDF from pandapower's ppci/makeBdc ----
pp.rundcpp(net, init='flat')
ppc = _pd2ppc(net)[0]
Bbus, Bf, Pbusinj, Pfinj, Cft = makeBdc(ppc['bus'], ppc['branch'])
Bbus_d = Bbus.toarray()
Bf_d = Bf.toarray()
slack = int(ppc['internal']['ac_slack_buses'][0])
non = [i for i in range(nb) if i != slack]
PTDF = np.zeros((Bf_d.shape[0], nb))
PTDF[:, non] = Bf_d[:, non] @ np.linalg.inv(Bbus_d[np.ix_(non, non)])

delta0 = np.zeros(nb)
delta0[0] = 1.0
# flow_b(t) = h_t*A_b + (P - d_t + r_t)*B_b
A = PTDF @ (B0 * G / Gtot - L)
B = PTDF @ (G / Gtot - delta0)
lim = limits.normal_mw.values

# ---- rigid (d = r = 0) ----
P_lo, P_hi = 0.0, np.inf
for ht in h:
    for j in range(len(lim)):
        lo = -lim[j] - ht * A[j]
        hi = lim[j] - ht * A[j]
        if abs(B[j]) < 1e-12:
            if lo > 1e-9 or hi < -1e-9:
                raise RuntimeError('infeasible without data centre')
        elif B[j] > 0:
            P_lo = max(P_lo, lo / B[j])
            P_hi = min(P_hi, hi / B[j])
        else:
            P_lo = max(P_lo, hi / B[j])
            P_hi = min(P_hi, lo / B[j])
rigid_value = min(P_hi, min((Gtot - ht * B0) for ht in h))

# ---- flexible LP ----
nvar = 1 + 2 * T
P_idx, d_start, r_start = 0, 1, 1 + T

rows, cols, vals, b_ub = [], [], [], []
counter = 0
def add_row(coeffs, b):
    global counter
    for c, v in coeffs:
        if abs(v) > 1e-15:
            rows.append(counter); cols.append(c); vals.append(v)
    b_ub.append(b)
    counter += 1

# line flow limits
for t, ht in enumerate(h):
    for j in range(len(lim)):
        add_row([(P_idx, B[j]), (d_start + t, -B[j]), (r_start + t, B[j])],
                lim[j] - ht * A[j])
        add_row([(P_idx, -B[j]), (d_start + t, B[j]), (r_start + t, -B[j])],
                lim[j] + ht * A[j])

# d <= 0.3 P, r <= 0.15 P
for t in range(T):
    add_row([(P_idx, -0.3), (d_start + t, 1.0)], 0.0)
    add_row([(P_idx, -0.15), (r_start + t, 1.0)], 0.0)

# R(t) <= C(t)
for t in range(T):
    coeffs = []
    for s in range(t + 1):
        coeffs += [(r_start + s, 1.0), (d_start + s, -1.0)]
    add_row(coeffs, 0.0)

# C(t-6) <= R(t), t = 7..T (0-based k = 6..T-1)
for k in range(6, T):
    coeffs = []
    for s in range(0, k - 6 + 1):
        coeffs.append((d_start + s, 1.0))
    for s in range(0, k + 1):
        coeffs.append((r_start + s, -1.0))
    add_row(coeffs, 0.0)

# total generation cannot exceed installed capacity
for t, ht in enumerate(h):
    add_row([(P_idx, 1.0), (d_start + t, -1.0), (r_start + t, 1.0)],
            Gtot - ht * B0)

A_ub = coo_matrix((vals, (rows, cols)), shape=(counter, nvar)).tocsr()
b_ub = np.array(b_ub, dtype=float)
A_eq = coo_matrix(([1.0] * T + [-1.0] * T,
                   (np.zeros(2 * T),
                    np.r_[d_start + np.arange(T), r_start + np.arange(T)])),
                  shape=(1, nvar)).tocsr()
b_eq = [0.0]
bounds = [(0, None)] * nvar
c = np.zeros(nvar)
c[P_idx] = -1.0

res = linprog(c, A_ub=A_ub, b_ub=b_ub, A_eq=A_eq, b_eq=b_eq,
              bounds=bounds, method='highs')
if not res.success:
    raise RuntimeError(f'flex LP failed: {res.message}')
flex_value = float(res.x[P_idx])

answer = {
    'value': round(flex_value, 9),
    'rigid_value': round(rigid_value, 9),
}
with open('answer.json', 'w', encoding='utf-8') as f:
    json.dump(answer, f)
print(answer)
print('saved answer.json')
