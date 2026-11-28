code = r'''
import numpy as np
import pandas as pd
import pandapower as pp
import json
import os
from scipy.optimize import linprog

# Read data
net = pp.from_json('network.json')
gens = pd.read_csv('generators.csv')
lims = pd.read_csv('limits.csv')
lp = pd.read_csv('load_profile.csv')

# PTDF matrix with slack at bus 12, using pandapower's default DC model.
buses = list(net.bus.index)
slack = 12
if os.path.exists('A.npy'):
    A = np.load('A.npy')
else:
    base = pp.create_empty_network(sn_mva=net.sn_mva)
    for _, b in net.bus.iterrows():
        pp.create_bus(base, vn_kv=b.vn_kv, name=b.get('name', None), index=b.name)
    for _, l in net.line.iterrows():
        pp.create_line_from_parameters(base, from_bus=l.from_bus, to_bus=l.to_bus,
            length_km=l.length_km, r_ohm_per_km=l.r_ohm_per_km,
            x_ohm_per_km=l.x_ohm_per_km, c_nf_per_km=l.c_nf_per_km,
            max_i_ka=l.max_i_ka, index=l.name)
    for _, tr in net.trafo.iterrows():
        pp.create_transformer_from_parameters(base, hv_bus=tr.hv_bus, lv_bus=tr.lv_bus,
            sn_mva=tr.sn_mva, vn_hv_kv=tr.vn_hv_kv, vn_lv_kv=tr.vn_lv_kv,
            vk_percent=tr.vk_percent, vkr_percent=tr.vkr_percent,
            pfe_kw=tr.pfe_kw, i0_percent=tr.i0_percent,
            shift_degree=tr.shift_degree, index=tr.name)
    pp.create_ext_grid(base, bus=slack, vm_pu=1.0, index=0)
    nl, nt = len(net.line), len(net.trafo)
    A = np.zeros((nl + nt, len(buses)))
    for col, i in enumerate(buses):
        if i == slack:
            continue
        bnet = base.deepcopy()
        pp.create_sgen(bnet, bus=i, p_mw=1.0, q_mvar=0.0)
        pp.rundcpp(bnet)  # pandapower default DC model
        A[:nl, col] = bnet.res_line.p_from_mw.values
        A[nl:, col] = bnet.res_trafo.p_hv_mw.values
    np.save('A.npy', A)

S = gens['p_max_mw'].sum()
G = gens.groupby('bus')['p_max_mw'].sum().to_dict()
L = net.load.groupby('bus')['p_mw'].sum()
B = L.sum()
Ldict = L.to_dict()
H = np.array([G.get(b, 0.0) / S * B - Ldict.get(b, 0.0) for b in buses])
D = np.array([G.get(b, 0.0) / S - (1.0 if b == 0 else 0.0) for b in buses])
alpha = A @ H
beta = A @ D
h = lp['h'].values
T = len(h)
limits = lims['normal_mw'].values

# Rigid case: x(t) = P for all t
A_ub_rigid = []
b_ub_rigid = []
for l in range(len(limits)):
    for ht in h:
        A_ub_rigid.append([beta[l]]);  b_ub_rigid.append(limits[l] - alpha[l] * ht)
        A_ub_rigid.append([-beta[l]]); b_ub_rigid.append(limits[l] + alpha[l] * ht)
for ht in h:  # total generation <= total capacity
    A_ub_rigid.append([1.0]); b_ub_rigid.append(S - B * ht)
res_rigid = linprog(np.array([-1.0]), A_ub=np.array(A_ub_rigid),
                    b_ub=np.array(b_ub_rigid), bounds=[(0, None)], method='highs')
rigid_value = -res_rigid.fun

# Flexible case variables: [P, d_1..d_T, r_1..r_T]
n = 1 + 2 * T
c = np.zeros(n); c[0] = -1.0
bounds = [(0, None)] + [(0, None)] * (2 * T)
rows = []
for l in range(len(limits)):
    al, bl, Llim = alpha[l], beta[l], limits[l]
    for t, ht in enumerate(h):
        row = np.zeros(n)
        row[0] = bl; row[1 + t] = -bl; row[1 + T + t] = bl
        rows.append((row, Llim - al * ht))
        rows.append((-row, Llim + al * ht))
for t in range(T):  # R(t) <= C(t)
    row = np.zeros(n)
    row[1:1 + t + 1] = -1.0
    row[1 + T:1 + T + t + 1] = 1.0
    rows.append((row, 0.0))
for t1 in range(1, T + 1):  # R(t) >= C(t-6)
    s = t1 - 6
    if s <= 0:
        continue
    row = np.zeros(n)
    row[1 + T:1 + T + t1] = -1.0
    row[1:1 + s] = 1.0
    rows.append((row, 0.0))
for t in range(T):  # d <= 0.3 P and r <= 0.15 P
    row = np.zeros(n); row[0] = -0.3; row[1 + t] = 1.0
    rows.append((row, 0.0))
    row = np.zeros(n); row[0] = -0.15; row[1 + T + t] = 1.0
    rows.append((row, 0.0))
for t, ht in enumerate(h):  # total generation <= total capacity
    row = np.zeros(n); row[0] = 1.0; row[1 + t] = -1.0; row[1 + T + t] = 1.0
    rows.append((row, S - B * ht))
A_eq = np.zeros((1, n))
A_eq[0, 1:1 + T] = -1.0
A_eq[0, 1 + T:1 + 2 * T] = 1.0
b_eq = [0.0]
res_flex = linprog(c, A_ub=np.array([r for r, _ in rows]),
                   b_ub=np.array([b for _, b in rows]),
                   A_eq=A_eq, b_eq=b_eq, bounds=bounds, method='highs')
assert res_flex.success, res_flex.message
flex_value = -res_flex.fun

ans = {'value': float(flex_value), 'rigid_value': float(rigid_value)}
with open('answer.json', 'w', encoding='utf-8') as f:
    json.dump(ans, f)
print(ans)
'''
open('solve.py', 'w', encoding='utf-8').write(code)
print('wrote solve.py')