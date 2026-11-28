import json, numpy as np
ans={"value": round(103.09577864583267,6), "rigid_value": round(77.776875,6)}
open('answer.json','w').write(json.dumps(ans))
print(open('answer.json').read())
# save solver script
src = '''"""T08 solver: max DC data-center rating P (rigid and flexible), DC power flow via pandapower PTDF."""
import numpy as np, pandas as pd, json, copy
import pandapower as pp
from scipy.optimize import linprog

net0 = pp.from_json('network.json'); nb = len(net0.bus); T = 24
gens = pd.read_csv('generators.csv'); lim = pd.read_csv('limits.csv'); lp = pd.read_csv('load_profile.csv')
pmax = gens.groupby('bus').p_max_mw.sum().reindex(range(nb), fill_value=0.0).values
Ptot = gens.p_max_mw.sum()
L0 = net0.load.groupby('bus').p_mw.sum().reindex(range(nb), fill_value=0.0).values
Ltot = L0.sum(); bus22 = 22
# PTDF from pandapower DC model (slack at bus 0)
base = copy.deepcopy(net0)
base.load['p_mw'] = 0.0; base.sgen['p_mw'] = 0.0
base.gen.drop(base.gen.index, inplace=True); base.ext_grid['bus'] = 0
PTDF = np.zeros((len(base.line)+len(base.trafo), nb))
for i in range(nb):
    if i == 0: continue
    n = copy.deepcopy(base); pp.create_sgen(n, bus=i, p_mw=1.0, q_mvar=0.0); pp.rundcpp(n)
    PTDF[:, i] = np.concatenate([n.res_line.p_from_mw.values, n.res_trafo.p_hv_mw.values])
e22 = np.zeros(nb); e22[bus22] = 1.0
a = PTDF @ (-L0 + pmax*Ltot/Ptot)     # flow = a*h + c*D
c = PTDF @ (pmax/Ptot - e22)
L = lim.normal_mw.values; h = lp.load_profile if False else pd.read_csv('load_profile.csv').h.values

# rigid: D(t) = P for all t
rigid = np.inf
for t in range(T):
    ub = np.inf
    for b in range(len(L)):
        if abs(c[b]) < 1e-12: continue
        p1 = (L[b]-a[b]*h[t])/c[b]; p2 = (-L[b]-a[b]*h[t])/c[b]
        ub = min(ub, max(p1,p2))
    rigid = min(rigid, ub)

# flexible LP
n = 1 + 2*T; A = []; bu = []
idd = lambda t: 1+t; idxr = lambda t: 1+T+t
for t in range(T):
    for b in range(len(L)):
        row = np.zeros(n); row[0] = c[b]; row[idd(t)] = -c[b]; row[idxr(t)] = c[b]
        A.append(row); bu.append(L[b]-a[b]*h[t])
        A.append(-row); bu.append(L[b]+a[b]*h[t])
for t in range(T):
    row = np.zeros(n); row[idd(t)] = 1; row[0] = -0.3; A.append(row); bu.append(0)
    row = np.zeros(n); row[idxr(t)] = 1; row[0] = -0.15; A.append(row); bu.append(0)
    row = np.zeros(n); row[0] = -1; row[idd(t)] = 1; row[idxr(t)] = -1; A.append(row); bu.append(0)
    row = np.zeros(n)
    for k in range(t+1): row[idxr(k)] += 1; row[idd(k)] -= 1
    A.append(row); bu.append(0)
    row2 = np.zeros(n)
    for k in range(0, t-3): row2[idd(k)] += 1
    for k in range(t+1): row2[idxr(k)] -= 1
    A.append(row2); bu.append(0)
row = np.zeros(n)
for t in range(T): row[idxr(t)] -= 1; row[idd(t)] += 1
A.append(row); bu.append(0); A.append(-row); bu.append(0)
obj = np.zeros(n); obj[0] = -1
res = linprog(obj, A_ub=np.array(A), b_ub=np.array(bu), bounds=[(0,None)]*(1+2*T), method='highs')
flex = res.x[0]
print('flex', flex, 'rigid', rigid)
json.dump({"value": round(flex,6), "rigid_value": round(rigid,6)}, open('answer.json','w'))
'''
open('solve.py','w').write(src)
import subprocess
print(subprocess.run(['python','solve.py'],capture_output=True,text=True))
print(open('answer.json').read())
