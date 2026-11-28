import json
ans={"value":414.7435,"dispatch":{"gen_0":20.0,"gen_1":20.0,"gen_2":83.7185,"gen_3":0.0,"gen_4":12.0,"gen_5":155.0,"gen_6":400.0,"gen_7":400.0,"gen_8":50.0,"gen_9":155.0,"sgen_0":20.0,"sgen_1":76.0,"sgen_2":76.0,"sgen_3":20.0,"sgen_4":76.0,"sgen_5":76.0,"sgen_6":100.0,"sgen_7":100.0,"sgen_8":197.0,"sgen_9":197.0,"sgen_10":12.0,"sgen_11":12.0,"sgen_12":12.0,"sgen_13":12.0,"sgen_14":155.0,"sgen_15":50.0,"sgen_16":50.0,"sgen_17":50.0,"sgen_18":50.0,"sgen_19":50.0,"sgen_20":155.0,"sgen_21":350.0,"ext_grid_0":197.0}}
with open('answer.json','w') as f: json.dump(ans,f,indent=2)

# save solving script
script = r'''
"""T02: maximize datacenter load at bus 8 under DC power flow, rule B.

Method:
  1. Read network with pandapower; branch limits from limits.csv, generator data from generators.csv.
  2. Build the exact linear DC flow model numerically from pandapower.rundcpp:
       F0     = flows for background loads only (all generators zero, slack at bus 12)
       PTDF_b = flows for +1 MW injection at bus b (slack at bus 12)
     The data center at bus 8 is an extra load, hence its column is -PTDF_8.
  3. Solve the LP with scipy.optimize.linprog(HiGHS):
       maximize dc  s.t.  sum(p_g) = total_load + dc, 0<=p_g<=p_max,
                         |F0 + A x| <= normal limits.
  4. Validate the resulting dispatch with pandapower.rundcpp.
"""
import copy, json
import numpy as np, pandas as pd, pandapower as pp
from scipy.optimize import linprog

net = pp.from_json('network.json')
gens = pd.read_csv('generators.csv')
limits = pd.read_csv('limits.csv')
branch_ids = [f'line_{i}' for i in range(len(net.line))] + [f'trafo_{i}' for i in range(len(net.trafo))]
normal = limits.set_index('branch_id').loc[branch_ids, 'normal_mw'].values
total_load = float(net.load.p_mw.sum())
dc_bus = 8

def clean(n):
    n = copy.deepcopy(n)
    n.load.drop(n.load.index, inplace=True)
    n.gen.drop(n.gen.index, inplace=True)
    n.sgen.drop(n.sgen.index, inplace=True)
    n.shunt.drop(n.shunt.index, inplace=True)
    n.ext_grid['min_p_mw'] = -1e9
    n.ext_grid['max_p_mw'] = 1e9
    return n

def flows(n):
    pp.rundcpp(n)
    return np.r_[n.res_line.p_from_mw.values, n.res_trafo.p_hv_mw.values]

n0 = clean(net)
for _, r in net.load.iterrows():
    pp.create_load(n0, bus=int(r.bus), p_mw=float(r.p_mw))
F0 = flows(n0)

nb = len(net.bus)
PTDF = np.zeros((len(branch_ids), nb))
for b in range(nb):
    n = clean(net)
    pp.create_sgen(n, bus=b, p_mw=1.0)
    PTDF[:, b] = flows(n)

ng = len(gens); nx = ng + 1; dc_idx = ng
A = np.zeros((len(branch_ids), nx))
for k, r in gens.reset_index(drop=True).iterrows():
    A[:, k] = PTDF[:, int(r.bus)]
A[:, dc_idx] = -PTDF[:, dc_bus]

Aub = np.vstack([A, -A])
bub = np.concatenate([normal - F0, normal + F0])
Aeq = np.zeros((1, nx)); Aeq[0, :ng] = 1.0; Aeq[0, dc_idx] = -1.0
c = np.zeros(nx); c[dc_idx] = -1.0
bounds = [(0.0, float(r.p_max_mw)) for _, r in gens.iterrows()] + [(0.0, None)]
res = linprog(c, A_ub=Aub, b_ub=bub, A_eq=Aeq, b_eq=[total_load],
              bounds=bounds, method='highs')
assert res.status == 0, res.message
x = res.x
dc = float(x[dc_idx])
dispatch = {r.gen_id: float(x[k]) for k, r in gens.reset_index(drop=True).iterrows()}

# validation with pandapower
nv = copy.deepcopy(net)
nv.load['p_mw'] *= 1.0
pp.create_load(nv, bus=dc_bus, p_mw=dc, name='datacenter')
for k, r in gens.iterrows():
    gid = r.gen_id
    if gid.startswith('gen_'):
        nv.gen.loc[int(gid.split('_')[1]), 'p_mw'] = dispatch[gid]
    elif gid.startswith('sgen_'):
        nv.sgen.loc[int(gid.split('_')[1]), 'p_mw'] = dispatch[gid]
# ext_grid_0 is the slack; its result must equal its dispatch (power balance)
pp.rundcpp(nv)
assert abs(nv.res_ext_grid.p_mw.iloc[0] - dispatch['ext_grid_0']) < 1e-6
fv = np.r_[nv.res_line.p_from_mw.values, nv.res_trafo.p_hv_mw.values]
assert np.max(np.abs(fv) - normal) < 1e-9

answer = {'value': round(dc, 6), 'dispatch': {k: round(v, 6) for k, v in dispatch.items()}}
with open('answer.json', 'w') as f:
    json.dump(answer, f, indent=2)
print(json.dumps(answer, indent=2))
'''
open('solve.py','w').write(script)
print(open('answer.json').read())
