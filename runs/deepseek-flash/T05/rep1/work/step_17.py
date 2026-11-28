code = r'''
"""T05: maximize datacenter load at bus 2 under normal + N-1 DC security, rule A dispatch.

Method:
 * DC flows are linear in bus injections: f = H @ P, with H (PTDF, w.r.t. a slack bus)
   obtained numerically from pandapower.rundcpp (1 MW injected at bus i, 1 MW withdrawn at slack).
   This guarantees the model is exactly pandapower's linearised DC model.
 * Rule A dispatch: P_i(D) = ((L+D)/S)*PM_i - Lb_i - D*delta(i,2)  => f(D) = f0 + D*f1 (affine).
 * Every constraint (normal state and each N-1 case) gives a linear bound on D; Dmax = min bound.
 * Report constraints whose |flow| >= 99.9% of their limit at Dmax, plus generation adequacy.
"""
import json, warnings
import numpy as np, pandas as pd, pandapower as pp, networkx as nx
warnings.filterwarnings('ignore')

net0 = pp.from_json('network.json')
nb = len(net0.bus)
br_ids = [f'line_{i}' for i in range(len(net0.line))] + [f'trafo_{i}' for i in range(len(net0.trafo))]
limits = pd.read_csv('limits.csv').set_index('branch_id')
gen = pd.read_csv('generators.csv')
SLACK = 12

PM = np.zeros(nb); Lb = np.zeros(nb)
for _, r in gen.iterrows():
    PM[int(r.bus)] += r.p_max_mw
for _, r in net0.load.iterrows():
    Lb[int(r.bus)] += r.p_mw * r.scaling
S, Lsum = gen.p_max_mw.sum(), Lb.sum()

def flows(n):
    return np.concatenate([n.res_line.p_from_mw.values, n.res_trafo.p_hv_mw.values])

def build(out=None):
    n = pp.from_json('network.json')
    for t in ('load', 'gen', 'sgen', 'shunt'):
        n[t].drop(n[t].index, inplace=True)
    n.ext_grid.at[n.ext_grid.index[0], 'bus'] = SLACK
    if out is not None:
        i = int(out.split('_')[1])
        n.line.at[i, 'in_service'] = False if out.startswith('line_') else True
        n.trafo.at[i, 'in_service'] = False if out.startswith('trafo_') else True
    sg = [pp.create_sgen(n, bus=b, p_mw=0.0) for b in range(nb)]
    ld = pp.create_load(n, bus=SLACK, p_mw=0.0)
    return n, sg, ld

def connected(n):
    G = nx.Graph(); G.add_nodes_from(range(nb))
    for _, r in n.line[n.line.in_service].iterrows(): G.add_edge(int(r.from_bus), int(r.to_bus))
    for _, r in n.trafo[n.trafo.in_service].iterrows(): G.add_edge(int(r.hv_bus), int(r.lv_bus))
    return nx.is_connected(G)

def PTDF(out=None):
    n, sg, ld = build(out)
    H = np.zeros((len(br_ids), nb))
    for i in range(nb):
        n.sgen.loc[sg, 'p_mw'] = 0.0; n.load.loc[ld, 'p_mw'] = 0.0
        if i != SLACK:
            n.sgen.at[sg[i], 'p_mw'] = 1.0; n.load.at[ld, 'p_mw'] = 1.0
        pp.rundcpp(n)
        H[:, i] = flows(n)
    return H

def coefs(H):
    A, B, C = H @ PM, H @ Lb, H[:, 2]
    return A * (Lsum / S) - B, A / S - C          # f(D) = f0 + D*f1

cases = [None] + br_ids                            # None = normal state
cons = []                                          # (branch, outage, f0, f1, limit)
f0, f1 = coefs(PTDF(None))
for b, name in enumerate(br_ids):
    cons.append((name, None, f0[b], f1[b], limits.loc[name, 'normal_mw']))
for ko in br_ids:
    n, _, _ = build(ko)
    if not connected(n):
        continue
    g0, g1 = coefs(PTDF(ko))
    for b, name in enumerate(br_ids):
        if name == ko:
            continue
        cons.append((name, ko, g0[b], g1[b], limits.loc[name, 'emergency_mw']))

# ---- maximise D subject to |f0 + f1*D| <= limit ----
Dmax = S - Lsum                                    # rule A feasibility: ratio <= 1
for (name, ko, c0, c1, lim) in cons:
    if abs(c1) < 1e-12:
        assert abs(c0) <= lim + 1e-9, (name, ko)
        continue
    for sgn in (1.0, -1.0):
        bound = (lim - sgn * c0) / (sgn * c1)
        if bound > 1e-9:
            Dmax = min(Dmax, bound)
assert Dmax >= 0, "no feasible datacenter power"
print(f"S={S} L={Lsum} Dmax={Dmax:.6f} MW, gen_ratio={(Lsum+Dmax)/S:.6f}, ratio={Dmax:.6f}")

hits = [(name, ko, abs(c0 + c1 * Dmax) / lim) for (name, ko, c0, c1, lim) in cons
        if abs(c0 + c1 * Dmax) / lim >= 0.999]
hits.sort(key=lambda x: -x[2])
for h in hits:
    print(f"{h[2]*100:9.4f}%  branch={h[0]:8s} outage={h[1]}")

answer = {"constraints": [{"branch": b, "outage": o} for b, o, _ in hits]}
if (Lsum + Dmax) / S >= 0.999:
    answer["constraints"].append({"branch": "generation_adequacy", "outage": None})
json.dump(answer, open('answer.json', 'w'), indent=1)
print(json.dumps(answer, indent=1))
'''
open('solve.py','w').write(code)
import subprocess
print(subprocess.run(['python','solve.py'],capture_output=True,text=True).stdout)
