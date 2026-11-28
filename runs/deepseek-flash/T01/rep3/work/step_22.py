script = r'''
"""T01: max data-center load at bus 8 under DC power flow (rule A dispatch)."""
import numpy as np, pandas as pd, json
import pandapower as pp
from scipy.optimize import linprog

net = pp.from_json('network.json')
gen = pd.read_csv('generators.csv')
lim = pd.read_csv('limits.csv')

# ---- linear DC model (per-bus kV base, branch x in p.u., trafo tap on HV side) ----
Sbase, nb = net.sn_mva, len(net.bus)
f, t, b = [], [], []
for _, r in net.line.iterrows():
    vn = net.bus.vn_kv[int(r.from_bus)]
    x = r.x_ohm_per_km * r.length_km * Sbase / vn**2
    f.append(int(r.from_bus)); t.append(int(r.to_bus)); b.append(1.0 / x)
for _, r in net.trafo.iterrows():
    x = r.vk_percent / 100.0 * Sbase / r.sn_mva
    tap = 1 + (r.tap_pos - r.tap_neutral) * r.tap_step_percent / 100.0
    f.append(int(r.hv_bus)); t.append(int(r.lv_bus)); b.append(1.0 / x / tap)
f, t, b = np.array(f), np.array(t), np.array(b)

Bbus = np.zeros((nb, nb))
M = np.zeros((len(b), nb))
for k in range(len(b)):
    Bbus[f[k], f[k]] += b[k]; Bbus[t[k], t[k]] += b[k]
    Bbus[f[k], t[k]] -= b[k]; Bbus[t[k], f[k]] -= b[k]
    M[k, f[k]] += b[k]; M[k, t[k]] -= b[k]
ref = int(net.ext_grid.bus.iloc[0])
idx = [i for i in range(nb) if i != ref]
T = np.zeros((nb, nb))
T[np.ix_(idx, idx)] = np.linalg.inv(Bbus[np.ix_(idx, idx)])
PTDF = M @ T                      # branch flow per unit bus injection

# ---- dispatch rule A: p_i = p_max_i * (load_bg + Pdc) / sum(p_max) ----
Ltot = net.load.p_mw.sum()
Ptot = gen.p_max_mw.sum()
bg = np.zeros(nb)
for _, r in net.load.iterrows():
    bg[int(r.bus)] += r.p_mw
gpm = np.zeros(nb)
for _, r in gen.iterrows():
    gpm[int(r.bus)] += r.p_max_mw
dc = np.zeros(nb); dc[8] = 1.0

P0 = gpm * Ltot / Ptot - bg            # injections at Pdc = 0
dP = gpm / Ptot - dc                   # d(injection)/d(Pdc)
F0, dF = PTDF @ P0, PTDF @ dP
Lv = lim.normal_mw.values

res = linprog(c=[-1.0], A_ub=np.concatenate([dF, -dF]).reshape(-1, 1),
              b_ub=np.concatenate([Lv - F0, Lv + F0]),
              bounds=[(0, None)], method='highs')
Pdc = -res.fun
Fl = F0 + dF * Pdc
print('max Pdc =', Pdc)
print('max |F|/limit =', np.max(np.abs(Fl) / Lv))
for k in range(len(Fl)):
    if abs(abs(Fl[k]) - Lv[k]) < 1e-6:
        print('binding:', lim.branch_id[k], Fl[k], Lv[k])

json.dump({'value': round(float(Pdc), 2)}, open('answer.json', 'w'))
'''
open('solve.py','w').write(script)
print(open('answer.json').read())
