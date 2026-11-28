src = r'''
"""T09: max datacenter rated power P with/without flexibility (DC power flow)."""
import json, copy
import numpy as np, pandas as pd, pandapower as pp
from scipy.optimize import linprog
from scipy.sparse import lil_matrix, csr_matrix

net = pp.from_json('network.json')
gen = pd.read_csv('generators.csv'); lim = pd.read_csv('limits.csv'); lp = pd.read_csv('load_profile.csv')
F = lim.normal_mw.values; h = lp.h.values
T = len(h); NB = len(F); nb = len(net.bus)
phi, rho, D = 0.3, 0.15, 6

# --- PTDF matrix from pandapower DC model (slack = ext_grid bus) ---
n = copy.deepcopy(net)
n.load['p_mw'] = 0.0; n.sgen['p_mw'] = 0.0; n.gen['p_mw'] = 0.0; n.shunt['p_mw'] = 0.0
sgs = [pp.create_sgen(n, bus=b, p_mw=0.0, q_mvar=0) for b in range(nb)]
H = []
for b in range(nb):
    n.sgen.loc[sgs, 'p_mw'] = 0.0
    n.sgen.at[sgs[b], 'p_mw'] = 1.0
    pp.rundcpp(n)
    H.append(np.concatenate([n.res_line.p_from_mw.values, n.res_trafo.p_hv_mw.values]))
H = np.array(H).T

load_b = np.zeros(nb)
for _, r in net.load.iterrows():
    load_b[int(r.bus)] += r.p_mw
L = load_b.sum()
G = np.zeros(nb)
for _, r in gen.iterrows():
    G[int(r.bus)] += r.p_max_mw
G = G / G.sum()
u = G.copy(); u[0] -= 1.0                       # datacenter at bus 0 is a load
A = H @ (G * L - load_b)                        # flow = h*A + Pdc*ul
ul = H @ u
assert lim.branch_id.tolist() == ['line_%d' % i for i in range(net.line.shape[0])] + \
       ['trafo_%d' % i for i in range(net.trafo.shape[0])]

# --- rigid ---
rigid = np.inf
for t in range(T):
    for l in range(NB):
        c = h[t] * A[l]
        ub = (F[l]-c)/ul[l] if ul[l] > 0 else ((-F[l]-c)/ul[l] if ul[l] < 0 else np.inf)
        rigid = min(rigid, ub)

# --- flexible LP: vars [P, d(1..T), r(1..T)] ---
nvar = 1 + 2*T
di = lambda t: 1 + t
ri = lambda t: 1 + T + t
K = 2*NB*T + 4*T
Aub = lil_matrix((K, nvar)); bub = np.zeros(K); k = 0
for t in range(T):
    for l in range(NB):
        c = h[t]*A[l]
        Aub[k, 0] = ul[l]; Aub[k, di(t)] = -ul[l]; Aub[k, ri(t)] = ul[l]; bub[k] = F[l]-c; k += 1
        Aub[k, 0] = -ul[l]; Aub[k, di(t)] = ul[l]; Aub[k, ri(t)] = -ul[l]; bub[k] = F[l]+c; k += 1
for t in range(T):
    Aub[k, 0] = -phi; Aub[k, di(t)] = 1.0; k += 1        # d(t) <= phi*P
for t in range(T):
    Aub[k, 0] = -rho; Aub[k, ri(t)] = 1.0; k += 1        # r(t) <= rho*P
for t in range(T):                                        # R(t) <= C(t)
    for s in range(t+1):
        Aub[k, ri(s)] += 1.0; Aub[k, di(s)] -= 1.0
    k += 1
for t in range(T):                                        # C(t-D) <= R(t)
    for s in range(0, t-D+1):
        Aub[k, di(s)] += 1.0
    for s in range(t+1):
        Aub[k, ri(s)] -= 1.0
    k += 1
Aeq = lil_matrix((1, nvar))
for s in range(T):
    Aeq[0, ri(s)] = 1.0; Aeq[0, di(s)] = -1.0             # R(T) = C(T)
res = linprog(c=np.r_[-1.0, np.zeros(2*T)], A_ub=csr_matrix(Aub), b_ub=bub,
              A_eq=csr_matrix(Aeq), b_eq=np.zeros(1), bounds=[(0, None)]*nvar, method='highs')
assert res.status == 0
flex = res.x[0]

ans = {"value": round(float(flex), 6), "rigid_value": round(float(rigid), 6)}
json.dump(ans, open('answer.json', 'w'), indent=2)
print(ans)
'''
open('solve.py','w').write(src)
import subprocess
print(subprocess.run(['python','solve.py'],capture_output=True,text=True))
print(open('answer.json').read())