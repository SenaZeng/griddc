code = r'''
"""T09: maximal datacenter rated power (rigid and flexible) for the DC network.

Model
-----
DC power flow is linear, so branch flows are a linear map of bus injections:
    f = A @ p_inj            (A built from pandapower.rundcpp by finite differences)
Bus injections under generation rule A (all units scale proportionally):
    p_inj,b = alpha_b * (h*D + u) - h*load0_b - u*[b == 0]
    alpha_b = (sum of p_max of units at bus b) / (sum of all p_max),  u = P - d + r
hence
    f(t) = h_t*A1 + u_t*B1 ,  A1 = A@(alpha*D - load0),  B1 = A@(alpha - e_0)
Constraints: |f_i(t)| <= L_i for every branch/hour.
Rigid:  u_t = P  -> closed-form max P (intersection of intervals).
Flexible: max P over (P,d,r) subject to the LP constraints of the task (phi=0.3, rho=0.15, D=6).
"""
import numpy as np, pandas as pd, scipy.sparse as sp, pandapower as pp, pandapower.create as pc, json
from scipy.optimize import linprog

net = pp.from_json('network.json'); lim = pd.read_csv('limits.csv')
gen = pd.read_csv('generators.csv'); lp = pd.read_csv('load_profile.csv')
nb, T = len(net.bus), len(lp); h = lp.h.values
D = net.load.p_mw.sum()
load0 = np.zeros(nb)
for b, v in zip(net.load.bus, net.load.p_mw): load0[b] += v
S = np.zeros(nb)
for b, v in zip(gen.bus, gen.p_max_mw): S[b] += v
alpha = S/S.sum()
L = lim.normal_mw.values; nbr = len(L)

# ---- linear bus-injection -> branch-flow map, straight from rundcpp ----
n2 = net.deepcopy(); n2.load['p_mw'] = 0.0
n2.gen['in_service'] = False; n2.sgen['in_service'] = False
idx = [pc.create_sgen(n2, b, p_mw=0.0) for b in range(nb)]
def flows():
    pp.rundcpp(n2, check_connectivity=False)
    return np.concatenate([n2.res_line.p_from_mw.values, n2.res_trafo.p_hv_mw.values])
A = np.zeros((nbr, nb))
for b in range(nb):
    for j in idx: n2.sgen.at[j, 'p_mw'] = 0.0
    n2.sgen.at[idx[b], 'p_mw'] = 1.0
    A[:, b] = flows()
A1 = A@(alpha*D - load0); B1 = A@(alpha - (np.arange(nb) == 0))

# ---- rigid ----
lo, hi = -np.inf, np.inf
for i in range(nbr):
    for t in range(T):
        a, b, l = h[t]*A1[i], B1[i], L[i]
        l1, u1 = sorted(((-l - a)/b, (l - a)/b))
        lo, hi = max(lo, l1), min(hi, u1)
rigid = hi if lo <= 0 else lo
rigid = max(rigid, 0.0)

# ---- flexible LP ----
iP, iD, iR, nv = 0, 1, 1+T, 1+2*T
rows, cols, vals, rhs, st = [], [], [], [], [0]
def add(ci, cv, b):
    r = st[0]
    for c, v in zip(ci, cv): rows.append(r); cols.append(c); vals.append(v)
    rhs.append(b); st[0] += 1
for t in range(T): add([iP, iD+t], [-0.3, 1.0], 0.0)          # d_t <= 0.3 P
for t in range(T): add([iP, iR+t], [-0.15, 1.0], 0.0)         # r_t <= 0.15 P
for t in range(T):                                            # R(t) >= C(t-6)
    ci = [iR+s for s in range(t+1)]; cv = [-1.0]*(t+1)
    if t-6 >= 0: ci += [iD+s for s in range(t-6+1)]; cv += [1.0]*(t-6+1)
    add(ci, cv, 0.0)
for t in range(T):                                            # R(t) <= C(t)
    add([iR+s for s in range(t+1)]+[iD+s for s in range(t+1)], [1.0]*(t+1)+[-1.0]*(t+1), 0.0)
add([iD+t for t in range(T)]+[iR+t for t in range(T)], [1.0]*T+[-1.0]*T, 0.0)
eq = st[0]-1                                                  # R(T) = C(T)
for i in range(nbr):
    for t in range(T):
        b0 = h[t]*A1[i]
        add([iP, iD+t, iR+t], [B1[i], -B1[i], B1[i]], L[i]-b0)
        add([iP, iD+t, iR+t], [-B1[i], B1[i], -B1[i]], L[i]+b0)
Asp = sp.csr_matrix((vals, (rows, cols)), shape=(st[0], nv)); bub = np.array(rhs)
c = np.zeros(nv); c[iP] = -1.0
res = linprog(c, A_ub=Asp, b_ub=bub, A_eq=Asp[[eq]], b_eq=bub[[eq]],
              bounds=[(0, None)]*nv, method='highs')
flex = -res.fun
x = res.x
print('flexible P =', round(flex, 6), ' rigid P =', round(rigid, 6))
# feasibility cross-check of the optimum (violations of the returned schedule)
d, r = x[1:1+T], x[1+T:]; u = flex - d + r
F = np.outer(A1, h) + np.outer(B1, u)
print('max |f|-L =', (np.abs(F)-L[:, None]).max())
C, R = np.cumsum(d), np.cumsum(r)
print('max backlog =', (C-R).max(), ' window ok =', min(R[t]-(C[t-6] if t >= 6 else 0) for t in range(T)) > -1e-8)
json.dump({"value": round(float(flex), 6), "rigid_value": round(float(rigid), 6)}, open('answer.json', 'w'))
print(open('answer.json').read())
'''
open('solve.py','w').write(code)
exec(compile(code,'solve.py','exec'))
