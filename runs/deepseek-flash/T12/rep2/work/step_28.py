code = r'''
"""T12: minimal deferrable fraction phi for a 157.3 MW data centre at bus 7.
DC power flow (pandapower.rundcpp linearised model), rule-A generation dispatch,
normal + N-1 branch limits, flexible data-centre schedule with 6-hour repayment.
"""
import numpy as np, pandas as pd, networkx as nx
import pandapower as pp
from scipy.optimize import linprog

P = 157.3            # data centre rating
RHO = 0.15           # r(t) <= 0.15 P
DWIN = 6             # repayment window
BUS = 7

net0 = pp.from_json('network.json')
nb, nl, nt = len(net0.bus), len(net0.line), len(net0.trafo)
lim = pd.read_csv('limits.csv')
gen = pd.read_csv('generators.csv')
lp = pd.read_csv('load_profile.csv')
T = len(lp)

# ---------- generator / load vectors ----------
gfrac = np.zeros(nb)
for _, r in gen.iterrows():
    gfrac[int(r.bus)] += r.p_max_mw / gen.p_max_mw.sum()
load = np.zeros(nb)
for _, r in net0.load.iterrows():
    load[int(r.bus)] += r.p_mw

# ---------- injection -> branch-flow matrices (normal + each N-1) ----------
def build():
    n = net0.deepcopy()
    n.load['p_mw'] = 0.0; n.sgen['p_mw'] = 0.0; n.gen['p_mw'] = 0.0
    idx = [pp.create_sgen(n, b, p_mw=0.0) for b in range(nb)]
    return n, idx

def Hmat(n0, idx, out=None):
    n = n0.deepcopy()
    if out is not None:
        typ, k = out
        if typ == 'line': n.line.at[k, 'in_service'] = False
        else:             n.trafo.at[k, 'in_service'] = False
    H = np.zeros((nl + nt, nb))
    for b in range(nb):
        n.sgen['p_mw'] = 0.0
        n.sgen.at[idx[b], 'p_mw'] = 1.0
        pp.rundcpp(n)
        H[:, b] = np.concatenate([n.res_line.sort_index().p_from_mw.values,
                                  n.res_trafo.sort_index().p_hv_mw.values])
    return H

nbase, idx = build()
H = {'none': Hmat(nbase, idx)}
MG = nx.MultiGraph()
for k, r in net0.line.iterrows():  MG.add_edge(r.from_bus, r.to_bus, key=('line', k))
for k, r in net0.trafo.iterrows(): MG.add_edge(r.hv_bus, r.lv_bus, key=('trafo', k))
branches = [('line', k) for k in range(nl)] + [('trafo', k) for k in range(nt)]
for c in branches:
    G2 = MG.copy(); G2.remove_edge(*c[0:1] and [], key=c) if False else None
    G2 = MG.copy(); G2.remove_edge(c[2-2] if False else (net0.line.loc[c[1]].from_bus if c[0]=='line' else net0.trafo.loc[c[1]].hv_bus),
                                   net0.line.loc[c[1]].to_bus if c[0]=='line' else net0.trafo.loc[c[1]].lv_bus, key=c)
    if nx.is_connected(G2):          # disconnected cases are not considered
        H[f'{c[0]}_{c[1]}'] = Hmat(nbase, idx, c)

# ---------- per-hour admissible interval for the data-centre power ----------
normal = lim.normal_mw.values
emerg = lim.emergency_mw.values
gv = gfrac.copy(); gv[BUS] -= 1.0          # dPc -> bus injections
lows = np.full(T, -np.inf); highs = np.full(T, np.inf)
for t in range(T):
    h = lp.h.values[t]
    p0 = gfrac * (h * load.sum()) - load * h     # injections at Pc = 0
    for name, Hm in H.items():
        lmv = normal if name == 'none' else emerg.copy()
        if name != 'none':
            k = lim.index[lim.branch_id == name][0]; lmv[k] = np.inf
        a = Hm @ p0; c = Hm @ gv
        for i in range(len(lim)):
            if not np.isfinite(lmv[i]): continue
            if abs(c[i]) < 1e-12:
                assert abs(a[i]) <= lmv[i] + 1e-9, ('infeasible even with Pc=0', t, name, i)
                continue
            b1 = (-lmv[i] - a[i]) / c[i]; b2 = (lmv[i] - a[i]) / c[i]
            lows[t] = max(lows[t], min(b1, b2)); highs[t] = min(highs[t], max(b1, b2))
assert (lows <= highs + 1e-9).all()

# ---------- LP: minimise the deferral cap u = phi*P ----------
NV = 2 * T + 1; iU = 2 * T
A = []; bu = []
for t in range(T):
    row = np.zeros(NV); row[t] = 1; row[iU] = -1;      A.append(row); bu.append(0)          # d_t <= u
    row = np.zeros(NV); row[t] = -1; row[T + t] = 1;   A.append(row); bu.append(highs[t] - P) # Pc <= hi
    row = np.zeros(NV); row[t] = 1; row[T + t] = -1;   A.append(row); bu.append(P - lows[t])  # Pc >= lo
    row = np.zeros(NV); row[t] = 1; row[T + t] = -1;   A.append(row); bu.append(P)            # Pc >= 0
    row = np.zeros(NV); row[T + t] = 1;                A.append(row); bu.append(RHO * P)      # r <= 0.15P
    row = np.zeros(NV); row[T:T + t + 1] = 1; row[:t + 1] = -1; A.append(row); bu.append(0)    # R(t)<=C(t)
    row = np.zeros(NV); row[:max(0, t - DWIN + 1)] = 1; row[T:T + t + 1] = -1
    A.append(row); bu.append(0)                                                              # R(t)>=C(t-6)
Aeq = np.zeros((1, NV)); Aeq[0, :T] = -1; Aeq[0, T:2 * T] = 1                                # R(T)=C(T)
c = np.zeros(NV); c[iU] = 1
res = linprog(c, A_ub=np.array(A), b_ub=np.array(bu), A_eq=Aeq, b_eq=[0],
              bounds=[(0, None)] * T + [(0, RHO * P)] * T + [(0, None)], method='highs')
assert res.status == 0, res.message
u = res.x[iU]; d = res.x[:T]; r = res.x[T:2 * T]; phi = u / P
Pc = P - d + r

# ---------- verification of the schedule against every limit ----------
worst = 0.0
for t in range(T):
    h = lp.h.values[t]
    p = gfrac * (h * load.sum() + Pc[t]) - load * h; p[BUS] -= Pc[t]
    for name, Hm in H.items():
        lmv = normal if name == 'none' else emerg.copy()
        if name != 'none':
            k = lim.index[lim.branch_id == name][0]; lmv[k] = np.inf
        worst = max(worst, (np.abs(Hm @ p) / lmv).max())
C = np.cumsum(d); R = np.cumsum(r)
assert worst <= 1 + 1e-6, worst
assert (R <= C + 1e-9).all()
assert all(R[t] >= (C[t - DWIN] if t >= DWIN else 0) - 1e-9 for t in range(T))
assert abs(R[-1] - C[-1]) < 1e-9
assert (d <= u + 1e-9).all() and (r <= RHO * P + 1e-9).all() and (Pc >= -1e-9).all()

print('u = phi*P =', u, '  phi =', phi, '  worst flow ratio =', worst)
import json
json.dump({'value': round(float(phi), 6)}, open('answer.json', 'w'))
print(open('answer.json').read())
'''
open('solve.py','w').write(code)
import subprocess
print(subprocess.run(['python','solve.py'],capture_output=True,text=True))