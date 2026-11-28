import json
ans={"value": 103.0957786458, "rigid_value": 77.776875}
open('answer.json','w').write(json.dumps(ans))
print(open('answer.json').read())

# write a clean, self-contained solver script for the record
code = r'''
"""T08: max data-center rated power P (DC power flow, rule A dispatch).
Steps:
1) Load network, generators.csv, limits.csv, load_profile.csv.
2) Build a numerical PTDF (sensitivity of branch flows to bus injections) using
   pandapower.rundcpp (linear model): one rundcpp run per bus with +1 MW injection.
3) Rule A dispatch: every unit p = p_max * (L_bg + Pc) / sum(p_max)
   => bus injections are affine in Pc (= P - d + r):
      p_inj = base(h) + u * Pc,  u[b] = sum(p_max at b)/sum(p_max) - 1{b == 22}
   => branch flow f_l = a_l(h) + c_l * Pc.
4) Max P by LP over P, d(t), r(t) with |f| <= normal limits and the
   deferral/repayment constraints; rigid case with d = r = 0.
"""
import json, numpy as np, pandas as pd, pandapower as pp
from scipy.optimize import linprog

NB = 24; DC_BUS = 22
net0 = pp.from_json('network.json')
gen = pd.read_csv('generators.csv')
limits = pd.read_csv('limits.csv').normal_mw.values
prof = pd.read_csv('load_profile.csv'); hs = prof.h.values; T = len(hs)
loads = net0.load[['bus','p_mw']].copy()
Ltot = loads.p_mw.sum(); Gtot = gen.p_max_mw.sum()

# ---- numerical PTDF from pandapower's DC model (slack = ext_grid bus 12) ----
def zero_net():
    n = pp.from_json('network.json')
    n.load['p_mw'] = 0.0; n.gen['p_mw'] = 0.0; n.sgen['p_mw'] = 0.0
    return n
A = []
for i in range(NB):
    n = zero_net()
    row = n.sgen.iloc[0].copy(); row['bus'] = i; row['p_mw'] = 1.0
    n.sgen.loc[len(n.sgen)] = row
    pp.rundcpp(n)
    A.append(np.concatenate([n.res_line.p_from_mw.values, n.res_trafo.p_hv_mw.values]))
A = np.array(A).T          # (nbranch, nbus)

pmax_bus = np.zeros(NB)
for _, g in gen.iterrows():
    pmax_bus[int(g.bus)] += g.p_max_mw
u = pmax_bus / Gtot; u[DC_BUS] -= 1.0
c = A @ u                  # branch flow per MW of data-center power

def basevec(h):
    p = h * Ltot / Gtot * pmax_bus
    for _, l in loads.iterrows():
        p[int(l.bus)] -= h * l.p_mw
    return p

def hour_bound(h):          # rigid (d=r=0) limit on P at hour with factor h
    a = A @ basevec(h); ub = np.inf
    for l in range(len(limits)):
        if abs(c[l]) > 1e-12:
            ub = min(ub, (limits[l]-a[l])/c[l] if c[l] > 0 else (-limits[l]-a[l])/c[l])
    return ub

rigid = min(hour_bound(h) for h in hs)

# ---------------- LP with flexibility ----------------
# vars: P, d(1..T), r(1..T)
n = 1 + 2*T
cobj = np.zeros(n); cobj[0] = -1.0
Aub, bub = [], []
for t in range(T):
    a = A @ basevec(hs[t])
    for l in range(len(limits)):
        row = np.zeros(n); row[0] = c[l]; row[1+t] = -c[l]; row[1+T+t] = c[l]
        Aub.append(row);  bub.append(limits[l]-a[l])
        Aub.append(-row); bub.append(limits[l]+a[l])
    row = np.zeros(n); row[0] = -0.30; row[1+t] = 1.0;   Aub.append(row); bub.append(0.0)
    row = np.zeros(n); row[0] = -0.15; row[1+T+t] = 1.0; Aub.append(row); bub.append(0.0)
for t in range(T):                       # R(t) <= C(t)
    row = np.zeros(n); row[1+T:1+T+t+1] = 1.0; row[1:1+t+1] = -1.0
    Aub.append(row); bub.append(0.0)
    row = np.zeros(n); row[1+T:1+T+t+1] = 1.0          # R(t) >= C(t-4)
    if t-4 >= 0: row[1:1+t-4+1] = -1.0
    Aub.append(-row); bub.append(0.0)
Aeq = np.zeros((1, n)); Aeq[0, 1+T:] = 1.0; Aeq[0, 1:1+T] = -1.0   # R(T)=C(T)
res = linprog(cobj, A_ub=np.array(Aub), b_ub=np.array(bub), A_eq=Aeq, b_eq=[0.0],
              bounds=[(0, None)]*(n), method='highs')
assert res.status == 0, res.message
P = res.x[0]; d = res.x[1:1+T]; r = res.x[1+T:]

# verification against direct DC power flow
def flows_direct(h, Pc):
    m = pp.from_json('network.json')
    m.load['p_mw'] = h * net0.load.p_mw.values
    f = (h*Ltot + Pc) / Gtot
    m.gen['p_mw'] = list(net0.gen.max_p_mw.values * f)
    m.sgen['p_mw'] = list(net0.sgen.max_p_mw.values * f)
    rw = m.load.iloc[0].copy(); rw['bus'] = DC_BUS; rw['p_mw'] = Pc
    m.load.loc[len(m.load)] = rw
    pp.rundcpp(m)
    return np.concatenate([m.res_line.p_from_mw.values, m.res_trafo.p_hv_mw.values])
assert max((np.abs(flows_direct(hs[t], P-d[t]+r[t])) - limits).max() for t in range(T)) < 1e-6
print('value =', P, 'rigid =', rigid)
json.dump({'value': float(P), 'rigid_value': float(rigid)}, open('answer.json','w'))
'''
open('solve.py','w').write(code)
import subprocess
print(subprocess.run(['python','solve.py'],capture_output=True,text=True))
print(open('answer.json').read())
