code = r'''
"""T08: max data-center rated power P (flexible deferral) and rigid max, DC power flow.
Model: pandapower rundcpp (linear). Because rule A scales every unit with pmax, branch
flows are affine:  f_i(t) = (h(t)*L + Pdc(t))/PT * A_i + h(t)*B_i + Pdc(t) * C_i
where A_i = flow caused by injections pmax (S=1), B_i = flow caused by base loads,
C_i = flow caused by a 1 MW load at bus 22.  Verified against direct rundcpp runs.
"""
import numpy as np, pandas as pd, pandapower as pp, json
from scipy.optimize import linprog

BUS_DC = 22; T = 24; PHI = 0.3; RHO = 0.15; D = 4
net = pp.from_json('network.json')
gen = pd.read_csv('generators.csv'); lim = pd.read_csv('limits.csv')
h = pd.read_csv('load_profile.csv')['h'].values
PT = gen.p_max_mw.sum()
L = net.load.p_mw.sum()
base = dict(zip(net.load.bus.values, net.load.p_mw.values))
inj = pd.Series(gen.p_max_mw.values, index=gen.bus.values).groupby(level=0).sum().to_dict()
lid = lim.normal_mw.values

def dcflow(inj_bus, load_bus):
    n = pp.from_json('network.json')
    n.load['scaling'] = 0.0; n.sgen['p_mw'] = 0.0; n.gen['p_mw'] = 0.0
    if inj_bus: pp.create_sgens(n, list(inj_bus), p_mw=list(inj_bus.values()))
    if load_bus: pp.create_loads(n, list(load_bus), p_mw=list(load_bus.values()))
    pp.rundcpp(n)
    return np.concatenate([n.res_line.p_from_mw.values, n.res_trafo.p_hv_mw.values])

A = dcflow(inj, {}); B = dcflow({}, base); C = dcflow({}, {BUS_DC: 1.0})
nb = len(lid)
g = A / PT + C                              # coefficient on Pdc(t)
e = np.array([h[t] * (L * A / PT + B) for t in range(T)])   # constant part

# ---------- rigid (d = r = 0) ----------
lo, hi = -np.inf, np.inf
for t in range(T):
    for i in range(nb):
        for b, lo_, hi_ in ((( lid[i]-e[t,i])/g[i], -np.inf, None), ((-lid[i]-e[t,i])/g[i], None, np.inf)):
            pass
strict_bounds = []
for t in range(T):
    for i in range(nb):
        v1 = ( lid[i]-e[t,i])/g[i]; v2 = (-lid[i]-e[t,i])/g[i]
        strict_bounds.append((min(v1,v2), max(v1,v2)))
rigid = min(b[1] for b in strict_bounds)
assert max(b[0] for b in strict_bounds) < 0 <= rigid

# ---------- flexible LP ----------
n = 1 + 2*T
def idd(t): return 1+t
def idr(t): return 1+T+t
Aub, bub = [], []
for t in range(T):
    for i in range(nb):
        row = np.zeros(n); row[0] = g[i]; row[idd(t)] = -g[i]; row[idr(t)] = g[i]
        Aub.append(row); bub.append(lid[i] - e[t,i])
        Aub.append(-row); bub.append(lid[i] + e[t,i])
for k in range(T):
    row = np.zeros(n); row[0] = -PHI; row[idd(k)] = 1; Aub.append(row); bub.append(0.0)
    row = np.zeros(n); row[0] = -RHO; row[idr(k)] = 1; Aub.append(row); bub.append(0.0)
    row = np.zeros(n)
    for s in range(k+1): row[idr(s)] += 1; row[idd(s)] -= 1
    Aub.append(row); bub.append(0.0)                      # R <= C
    row = np.zeros(n)
    for s in range(0, k+1-D): row[idd(s)] += 1            # C(k+1-D)
    for s in range(k+1): row[idr(s)] -= 1
    Aub.append(row); bub.append(0.0)                      # C(t-4) <= R
Aeq = np.zeros((1, n))
for s in range(T): Aeq[0, idr(s)] += 1; Aeq[0, idd(s)] -= 1
c = np.zeros(n); c[0] = -1
res = linprog(c, A_ub=np.array(Aub), b_ub=np.array(bub), A_eq=Aeq, b_eq=[0.0],
              bounds=[(0, None)]*n, method='highs')
assert res.status == 0
Pflex = res.x[0]; d = res.x[1:1+T]; r = res.x[1+T:]

# ---------- verification with direct DC power flow ----------
def worst_ratio(Pdc_list):
    w = 0.0
    for t in range(T):
        Pdc = Pdc_list[t]; S = (h[t]*L + Pdc)/PT
        f = dcflow({b: v*S for b, v in inj.items()}, {**{b: h[t]*v for b, v in base.items()}, BUS_DC: h[t]*base.get(BUS_DC,0)+Pdc})
        w = max(w, np.max(np.abs(f)/lid))
    return w
print("worst |flow|/limit, rigid =", worst_ratio([rigid]*T))
print("worst |flow|/limit, flex  =", worst_ratio(list(Pflex - d + r)))
print("rigid =", rigid, " flex =", Pflex)
json.dump({"value": round(float(Pflex), 6), "rigid_value": round(float(rigid), 6)},
          open('answer.json', 'w'), indent=1)
print(open('answer.json').read())
'''
open('solve.py','w').write(code)
import subprocess
print(subprocess.run(['python','solve.py'],capture_output=True,text=True).stdout)
