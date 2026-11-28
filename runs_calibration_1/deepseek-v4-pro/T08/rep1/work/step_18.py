import json
code = '''import json
import numpy as np
import pandas as pd
import pandapower as pp
from scipy.optimize import linprog

# ---------- read data ----------
net0 = pp.from_json('network.json')
gens = pd.read_csv('generators.csv')
limits = pd.read_csv('limits.csv')
load_profile = pd.read_csv('load_profile.csv')
h = load_profile['h'].to_numpy(dtype=float)
T = len(h)
L = limits['normal_mw'].to_numpy(dtype=float)  # normal limits only (n1=false)
sum_max = gens['p_max_mw'].sum()

def dc_flows(h_bg, p_dc):
    """Return line/trafo active flows (from-bus side) for background scaling h_bg and datacenter p_dc."""
    net = pp.from_json('network.json')
    total_load = h_bg * net.load['p_mw'].sum() + p_dc
    # model every unit in generators.csv as a fixed injection; keep ext_grid as reference slack
    net.gen.drop(net.gen.index, inplace=True)
    net.sgen.drop(net.sgen.index, inplace=True)
    for _, g in gens.iterrows():
        pp.create_sgen(net, g['bus'], p_mw=g['p_max_mw'] / sum_max * total_load,
                       name=str(g['gen_id']))
    net.load['p_mw'] = net.load['p_mw'] * h_bg
    if p_dc != 0.0:
        pp.create_load(net, 22, p_mw=p_dc, name='dc')
    pp.rundcpp(net)
    return (net.res_line['p_from_mw'].to_numpy(dtype=float),
            net.res_trafo['p_hv_mw'].to_numpy(dtype=float))

# Sensitivities: flow = A*h + B*p_dc
A_line, A_trafo = dc_flows(1.0, 0.0)
B_line, B_trafo = dc_flows(0.0, 1.0)
A = np.concatenate([A_line, A_trafo])
B = np.concatenate([B_line, B_trafo])
nB = len(L)

# ---------- rigid case: d=r=0 => p_dc = P ----------
A_ub, b_ub = [], []
for k in range(nB):
    for ht in h:
        A_ub.append([B[k]]); b_ub.append(L[k] - A[k]*ht)
        A_ub.append([-B[k]]); b_ub.append(L[k] + A[k]*ht)
res_rigid = linprog([-1.0], A_ub=np.array(A_ub), b_ub=np.array(b_ub),
                    bounds=[(0, None)], method='highs')
rigid_value = float(res_rigid.x[0])

# ---------- flexible case ----------
# variables: [P, d_0..d_{T-1}, r_0..r_{T-1}]
N = 1 + 2*T
c = np.zeros(N); c[0] = -1.0
A_ub, b_ub = [], []
# bounds: d_t <= 0.3 P, r_t <= 0.15 P
for t in range(T):
    row = np.zeros(N); row[0] = -0.3; row[1+t] = 1.0
    A_ub.append(row); b_ub.append(0.0)
    row = np.zeros(N); row[0] = -0.15; row[1+T+t] = 1.0
    A_ub.append(row); b_ub.append(0.0)
# R(t) <= C(t)
for t in range(T):
    row = np.zeros(N)
    for s in range(t+1):
        row[1+T+s] += 1.0
        row[1+s] -= 1.0
    A_ub.append(row); b_ub.append(0.0)
# C(t-4) <= R(t), t >= 5  (for t <= 4 this is covered by r >= 0)
for t in range(4, T):
    row = np.zeros(N)
    for s in range(t-3):          # hours 1..(t-4), 0-based 0..t-4
        row[1+s] += 1.0
    for s in range(t+1):          # hours 1..t, 0-based 0..t
        row[1+T+s] -= 1.0
    A_ub.append(row); b_ub.append(0.0)
# branch limits for all hours
for k in range(nB):
    for t, ht in enumerate(h):
        row = np.zeros(N)
        row[0] = B[k]; row[1+t] = -B[k]; row[1+T+t] = B[k]
        A_ub.append(row); b_ub.append(L[k] - A[k]*ht)
        row = np.zeros(N)
        row[0] = -B[k]; row[1+t] = B[k]; row[1+T+t] = -B[k]
        A_ub.append(row); b_ub.append(L[k] + A[k]*ht)
# final no backlog: sum d = sum r
A_eq = np.zeros((1, N))
for t in range(T):
    A_eq[0, 1+t] = 1.0
    A_eq[0, 1+T+t] = -1.0
b_eq = [0.0]
res_flex = linprog(c, A_ub=np.array(A_ub), b_ub=np.array(b_ub),
                   A_eq=A_eq, b_eq=np.array(b_eq),
                   bounds=[(0, None)]*N, method='highs')
value = float(-res_flex.fun)

with open('answer.json', 'w') as f:
    json.dump({'value': value, 'rigid_value': rigid_value}, f)
print({'value': value, 'rigid_value': rigid_value})
'''
open('solve.py','w').write(code)
print('solve.py written')
