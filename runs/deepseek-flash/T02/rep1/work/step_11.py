src = '''"""T02: max data-center load at bus 8, DC power flow, rule B (free dispatch)."""
import json, copy, numpy as np, pandas as pd, pandapower as pp
from scipy.optimize import linprog

EPS = 1e-3   # safety margin on branch limits (MW)

net = pp.from_json('network.json')
gens = pd.read_csv('generators.csv')      # authoritative unit list / p_max
limits = pd.read_csv('limits.csv')        # authoritative branch limits
BUSD = 8                                  # data-center bus

buses = list(net.bus.index); nb = len(buses)
bidx = {b: i for i, b in enumerate(buses)}

# ---- PTDF matrix from pandapower's linear DC model (rundcpp) ----
nbr = len(net.line) + len(net.trafo)
H = np.zeros((nbr, nb))
for i, b in enumerate(buses):
    n = copy.deepcopy(net)
    n.load['p_mw'] = 0.0; n.load['q_mvar'] = 0.0
    n.gen['p_mw'] = 0.0; n.sgen['p_mw'] = 0.0; n.sgen['q_mvar'] = 0.0
    n.load.loc[len(n.load)] = dict(name=None, bus=b, p_mw=1.0, q_mvar=0.0,
                                   const_z_percent=0, const_i_percent=0, scaling=1.0,
                                   in_service=True, type=None, controllable=False)
    pp.rundcpp(n)
    H[:, i] = -np.concatenate([n.res_line.p_from_mw.values, n.res_trafo.p_hv_mw.values])

load_bus = np.zeros(nb)
for _, r in net.load.iterrows():
    load_bus[bidx[r.bus]] += r.p_mw          # h = 1 for the single hour

nu = len(gens)
A = np.zeros((nb, nu))
for j, (_, r) in enumerate(gens.iterrows()):
    A[bidx[r.bus], j] = 1.0
pmax = gens.p_max_mw.values

# ---- LP: variables [P_gen (nu), P_dc] ----
n = nu + 1
c = np.zeros(n); c[-1] = -1.0
Aeq = np.zeros((1, n)); Aeq[0, :nu] = 1.0; Aeq[0, nu] = -1.0
HA = H @ A; Hl = H @ load_bus
Aub, bub = [], []
for b in range(nbr):
    row = np.zeros(n); row[:nu] = HA[b]; row[nu] = -H[b, BUSD]
    Aub += [row, -row]
    bub += [limits.normal_mw.values[b] - EPS + Hl[b],
            limits.normal_mw.values[b] - EPS - Hl[b]]
bounds = [(0.0, pmax[j]) for j in range(nu)] + [(0.0, None)]
res = linprog(c, A_ub=np.array(Aub), b_ub=np.array(bub), A_eq=Aeq,
              b_eq=[load_bus.sum()], bounds=bounds, method='highs')
x = np.round(res.x[:nu], 6)
dc = round(x.sum() - load_bus.sum(), 6)

inj = A @ x - load_bus; inj[BUSD] -= dc
f = H @ inj
assert (np.abs(f) <= limits.normal_mw.values).all()
disp = {g: float(v) for g, v in zip(gens.gen_id, x)}
json.dump({"value": dc, "dispatch": disp}, open('answer.json', 'w'), indent=1)
print('max data-center power = %.4f MW' % dc)
'''
open('solve.py','w').write(src)
print(json.load(open('answer.json'))['value'])
