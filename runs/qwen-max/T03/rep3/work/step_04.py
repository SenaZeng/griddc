code = '''
import pandapower as pp
import pandas as pd
import numpy as np
import networkx as nx
import json

net0 = pp.from_json('network.json')
gens = pd.read_csv('generators.csv')
limits = pd.read_csv('limits.csv')
h = float(pd.read_csv('load_profile.csv').iloc[0]['h'])

# background loads
base_load = float((net0.load.p_mw * net0.load.scaling * net0.load.in_service).sum()) * h
sum_pmax = float(gens.p_max_mw.sum())
print('base_load', base_load, 'sum_pmax', sum_pmax)

# build clean network: loads scaled by h, generation only from generators.csv
net = pp.from_json('network.json')
net.gen = net.gen.iloc[0:0]
net.sgen = net.sgen.iloc[0:0]
net.ext_grid = net.ext_grid.iloc[0:0]
net.poly_cost = net.poly_cost.iloc[0:0]
net.load.p_mw = net.load.p_mw * h
net.load.q_mvar = 0.0
for _, g in gens.iterrows():
    pp.create_sgen(net, bus=int(g.bus), p_mw=0.0, q_mvar=0.0, name=g.gen_id)
# data center load at bus 1
dc_idx = pp.create_load(net, bus=1, p_mw=0.0, q_mvar=0.0, name='datacenter')
# slack (injections balanced -> slack contribution zero); reference angle only
pp.create_ext_grid(net, bus=12, vm_pu=1.0, va_degree=0.0)

pmax = gens.p_max_mw.values
gbuses = gens.bus.values.astype(int)

def set_dispatch(Pdc):
    total = base_load + Pdc
    p = pmax * total / sum_pmax
    net.sgen.p_mw = p
    net.load.at[dc_idx, 'p_mw'] = Pdc

# branch list
branches = []
for _, r in limits.iterrows():
    kind, idx = r.branch_id.split('_'); idx = int(idx)
    if kind == 'line':
        fb, tb = int(net.line.at[idx,'from_bus']), int(net.line.at[idx,'to_bus'])
    else:
        fb, tb = int(net.trafo.at[idx,'hv_bus']), int(net.trafo.at[idx,'lv_bus'])
    assert fb == int(r.from_bus) and tb == int(r.to_bus), r.branch_id
    branches.append((kind, idx, fb, tb, float(r.normal_mw), float(r.emergency_mw)))

def flows():
    pp.rundcpp(net, check_connectivity=False)
    f = []
    for kind, idx, *_ in branches:
        if kind == 'line':
            f.append(float(net.res_line.at[idx,'p_from_mw']))
        else:
            f.append(float(net.res_hv_mw') if False else float(net.res_trafo.at[idx,'p_hv_mw']))
    return np.array(f)

def connected(out=None):
    G = nx.Graph()
    G.add_nodes_from(net.bus.index)
    for kind, idx, fb, tb, _, _ in branches:
        if out == (kind, idx):
            continue
        ins = net.line.at[idx,'in_service'] if kind=='line' else net.trafo.at[idx,'in_service']
        if ins:
            G.add_edge(fb, tb)
    return nx.is_connected(G)

def scenario(out=None):
    # returns a (flows at Pdc=0), b (slope)
    if out is not None:
        kind, idx = out
        if kind=='line': net.line.at[idx,'in_service'] = False
        else: net.trafo.at[idx,'in_service'] = False
    set_dispatch(0.0); f0 = flows()
    set_dispatch(1.0); f1 = flows()
    if out is not None:
        kind, idx = out
        if kind=='line': net.line.at[idx,'in_service'] = True
        else: net.trafo.at[idx,'in_service'] = True
    return f0, f1 - f0

normal = np.array([b[4] for b in branches])
emerg  = np.array([b[5] for b in branches])

lo, hi = 0.0, sum_pmax - base_load  # gen cap constraint (rule A ratio <= 1)
binding = None

def apply(a, b, L, tag):
    global lo, hi, binding
    # |a + b*P| <= L  ->  interval
    for s in (1.0, -1.0):
        A = s*b; B = s*a - L   # A*P + B <= 0
        if abs(A) < 1e-12:
            if B > 1e-9:
                hi = min(hi, -1.0)  # infeasible
            continue
        pbound = -B/A
        if A > 0:
            if pbound < hi:
                hi = pbound; binding = (tag, 'upper')
        else:
            if pbound > lo:
                lo = pbound; binding = (tag, 'lower')

a, b = scenario(None)
apply(a, b, normal, 'base')
skipped = []
for kind, idx, *_ in branches:
    if not connected((kind, idx)):
        skipped.append(f'{kind}_{idx}')
        continue
    a, b = scenario((kind, idx))
    apply(a, b, emerg, f'N-1 {kind}_{idx}')

print('skipped (islanding):', skipped)
print('feasible interval:', lo, hi, 'binding:', binding)
ans = hi if hi >= lo else None
print('answer Pdc_max =', ans)

# verify at answer
Pdc = ans
set_dispatch(Pdc)
pp.rundcpp(net, check_connectivity=False)
fbase = flows()
ok = np.all(np.abs(fbase) <= normal + 1e-6)
print('base ok', ok, 'max ratio', np.max(np.abs(fbase)/normal))
worst = 0
for kind, idx, *_ in branches:
    if f'{kind}_{idx}' in skipped: continue
    if kind=='line': net.line.at[idx,'in_service'] = False
    else: net.trafo.at[idx,'in_service'] = False
    pp.rundcpp(net, check_connectivity=False)
    fc = flows()
    r = np.max(np.abs(fc)/emerg)
    worst = max(worst, r)
    if kind=='line': net.line.at[idx,'in_service'] = True
    else: net.trafo.at[idx,'in_service'] = True
print('worst N-1 ratio', worst)
print('ext_grid p (should ~0):', net.res_ext_grid.p_mw.values)

json.dump({'value': round(float(ans), 2)}, open('answer.json','w'))
'''
open('solve.py','w').write(code)
import subprocess
r = subprocess.run(['python','solve.py'], capture_output=True, text=True)
print(r.stdout)
print(r.stderr[-3000:] if r.stderr else '')