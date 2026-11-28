script = r'''import json
import numpy as np
import pandas as pd
import pandapower as pp
from scipy.optimize import linprog

# ---- read data ----
net = pp.from_json('network.json')
gens = pd.read_csv('generators.csv')
limits = pd.read_csv('limits.csv')
profile = pd.read_csv('load_profile.csv')

S = float(gens.p_max_mw.sum())          # total generator capacity
B = float(net.load.p_mw.sum())          # background load at h = 1
load_p = net.load.p_mw.copy()
h = profile.h.values.astype(float)
L = limits.normal_mw.values.astype(float)
T = 24
n_branch = len(L)

def run_dc(total_load, h_bg, dc_power):
    """Return line and trafo active flows for a given hour scenario.

    Generators (including ext_grid_0 from generators.csv) are dispatched by
    rule A.  The original ext_grid element acts as the slack bus; all other
    units are scheduled, so the slack output is exactly the ext_grid_0 share.
    """
    n = pp.from_json('network.json')
    for idx in n.load.index:
        n.load.at[idx, 'p_mw'] = load_p[idx] * h_bg
    if dc_power != 0.0:
        pp.create_load(n, 22, p_mw=dc_power, q_mvar=0.0, name='dc')
    for idx in n.gen.index:
        p = gens.loc[gens.gen_id == f'gen_{idx}', 'p_max_mw'].iloc[0]
        n.gen.at[idx, 'p_mw'] = p / S * total_load
    for idx in n.sgen.index:
        p = gens.loc[gens.gen_id == f'sgen_{idx}', 'p_max_mw'].iloc[0]
        n.sgen.at[idx, 'p_mw'] = p / S * total_load
    pp.rundcpp(n, trafo_model='pi', init='flat')
    line_flows = n.res_line.p_from_mw.values.copy()
    trafo_flows = n.res_trafo.p_hv_mw.values.copy()
    return line_flows, trafo_flows

# ---- base background flow (h=1) and sensitivity to an extra MW of DC ----
F0_line, F0_trafo = run_dc(B, 1.0, 0.0)
F1_line, F1_trafo = run_dc(B + 1.0, 1.0, 1.0)
s_line = F1_line - F0_line
s_trafo = F1_trafo - F0_trafo

F0 = np.concatenate([F0_line, F0_trafo])
s = np.concatenate([s_line, s_trafo])

# ---- linear programming ----
n_vars = 1 + 2 * T
P_idx = 0
d_idx = lambda t: 1 + (t - 1)
r_idx = lambda t: 1 + T + (t - 1)

A_ub, b_ub = [], []
A_eq, b_eq = [], []

# 0 <= d(t) <= 0.3 P ; 0 <= r(t) <= 0.15 P
for t in range(1, T + 1):
    row = np.zeros(n_vars); row[P_idx] = -0.3; row[d_idx(t)] = 1.0
    A_ub.append(row); b_ub.append(0.0)
for t in range(1, T + 1):
    row = np.zeros(n_vars); row[P_idx] = -0.15; row[r_idx(t)] = 1.0
    A_ub.append(row); b_ub.append(0.0)

# R(t) <= C(t)
for t in range(1, T + 1):
    row = np.zeros(n_vars)
    for i in range(1, t + 1):
        row[r_idx(i)] += 1.0
        row[d_idx(i)] -= 1.0
    A_ub.append(row); b_ub.append(0.0)

# C(t-4) <= R(t)
for t in range(1, T + 1):
    row = np.zeros(n_vars)
    upto = t - 4
    if upto > 0:
        for i in range(1, upto + 1):
            row[d_idx(i)] += 1.0
    for i in range(1, t + 1):
        row[r_idx(i)] -= 1.0
    A_ub.append(row); b_ub.append(0.0)

# branch flow limits: |h_t F0_b + s_b (P - d_t + r_t)| <= L_b
for b in range(n_branch):
    sb = s[b]
    for t in range(1, T + 1):
        ht = h[t - 1]
        row = np.zeros(n_vars)
        row[P_idx] = sb; row[d_idx(t)] = -sb; row[r_idx(t)] = sb
        A_ub.append(row); b_ub.append(float(L[b] - ht * F0[b]))
        row = np.zeros(n_vars)
        row[P_idx] = -sb; row[d_idx(t)] = sb; row[r_idx(t)] = -sb
        A_ub.append(row); b_ub.append(float(L[b] + ht * F0[b]))

# R(T) = C(T)
row = np.zeros(n_vars)
for i in range(1, T + 1):
    row[r_idx(i)] += 1.0
    row[d_idx(i)] -= 1.0
A_eq.append(row); b_eq.append(0.0)

res = linprog(c=[-1.0] + [0.0] * (n_vars - 1),
              A_ub=np.array(A_ub), b_ub=np.array(b_ub),
              A_eq=np.array(A_eq), b_eq=np.array(b_eq),
              bounds=[(0.0, None)] * n_vars,
              method='highs')
assert res.success, res.message
P_flex = float(res.x[P_idx])

# rigid case: d = r = 0, only P is variable
A_ub_r, b_ub_r = [], []
for b in range(n_branch):
    for t in range(T):
        A_ub_r.append([s[b]]); b_ub_r.append(float(L[b] - h[t] * F0[b]))
        A_ub_r.append([-s[b]]); b_ub_r.append(float(L[b] + h[t] * F0[b]))
res_r = linprog(c=[-1.0], A_ub=np.array(A_ub_r), b_ub=np.array(b_ub_r),
                bounds=[(0.0, None)], method='highs')
assert res_r.success, res_r.message
P_rigid = float(res_r.x[0])

answer = {'value': P_flex, 'rigid_value': P_rigid}
with open('answer.json', 'w', encoding='utf-8') as f:
    json.dump(answer, f, indent=2)
    f.write('\n')
print(answer)
'''
with open('solve_T08.py', 'w', encoding='utf-8') as f:
    f.write(script)
print('script written')
