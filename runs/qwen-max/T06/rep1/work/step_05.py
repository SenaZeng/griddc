import pandapower as pp
import pandas as pd, numpy as np, networkx as nx, json

net = pp.from_json('network.json')
gens = pd.read_csv('generators.csv')
limits = pd.read_csv('limits.csv').set_index('branch_id')
task = json.load(open('task.json'))
h = float(pd.read_csv('load_profile.csv').h.iloc[0])

# apply modified limits
limits.loc[task['branch'], 'normal_mw'] = task['new_limits'][0]
limits.loc[task['branch'], 'emergency_mw'] = task['new_limits'][1]

Pmax = gens.p_max_mw.values
tot = Pmax.sum()
print('total pmax', tot)

# background load per bus
bg = np.zeros(len(net.bus))
for _, r in net.load.iterrows():
    if r.in_service:
        bg[int(r.bus)] += h * r.p_mw * r.scaling
Lbg = bg.sum()
print('background load', Lbg)

# verify gen mapping
for _, r in gens.iterrows():
    gid = r.gen_id
    if gid.startswith('sgen'):
        assert int(net.sgen.at[int(gid.split('_')[1]), 'bus']) == r.bus
    elif gid.startswith('ext'):
        assert int(net.ext_grid.at[int(gid.split('_')[2]), 'bus']) == r.bus
    else:
        assert int(net.gen.at[int(gid.split('_')[1]), 'bus']) == r.bus

# add data center load
dc_idx = pp.create_load(net, bus=task['bus'], p_mw=0.0, q_mvar=0.0)

def set_dispatch(pdc):
    L = Lbg + pdc
    for _, r in gens.iterrows():
        p = r.p_max_mw * L / tot
        gid = r.gen_id
        if gid.startswith('sgen'):
            net.sgen.at[int(gid.split('_')[1]), 'p_mw'] = p
        elif gid.startswith('ext'):
            net.ext_grid.at[int(gid.split('_')[2]), 'p_mw'] = p
        else:
            net.gen.at[int(gid.split('_')[1]), 'p_mw'] = p
    net.load.at[dc_idx, 'p_mw'] = pdc

branches = list(limits.index)
def flows():
    pp.rundcpp(net)
    f = {}
    for b in branches:
        et, i = b.split('_'); i = int(i)
        if et == 'line':
            f[b] = net.res_line.at[i, 'p_from_mw']
        else:
            f[b] = net.res_trafo.at[i, 'p_hv_mw']
    return f

def connected(out=None):
    G = nx.Graph()
    G.add_nodes_from(net.bus.index)
    for i, r in net.line.iterrows():
        if r.in_service and not (out == f'line_{i}'):
            G.add_edge(r.from_bus, r.to_bus)
    for i, r in net.trafo.iterrows():
        if r.in_service and not (out == f'trafo_{i}'):
            G.add_edge(r.hv_bus, r.lv_bus)
    return nx.is_connected(G)

# compute affine coefficients f = a + b*pdc for base and each contingency
cases = []
# base
set_dispatch(0.0); f0 = flows()
set_dispatch(100.0); f1 = flows()
cases.append(('base', {b: (f0[b], (f1[b]-f0[b])/100.0) for b in branches}, 'normal_mw'))
# contingencies
for out in branches:
    if not connected(out):
        print('skip disconnected outage', out); continue
    et, i = out.split('_'); i = int(i)
    net[et].at[i, 'in_service'] = False
    set_dispatch(0.0); f0 = flows()
    set_dispatch(100.0); f1 = flows()
    net[et].at[i, 'in_service'] = True
    coef = {b: (f0[b], (f1[b]-f0[b])/100.0) for b in branches if b != out}
    cases.append((out, coef, 'emergency_mw'))

lo, hi = 0.0, np.inf
binding = None
for name, coef, limcol in cases:
    for b, (a, s) in coef.items():
        lim = limits.at[b, limcol]
        # -lim <= a + s*x <= lim
        for target in (lim, -lim):
            if abs(s) < 1e-12:
                if abs(a) > lim + 1e-9:
                    print('INFEASIBLE constant', name, b, a, lim)
                continue
            x = (target - a)/s
            if s > 0:
                if x < hi: hi, binding = x, (name, b, limcol, 'upper')
            else:
                if x > lo: lo = x
print('lo', lo, 'hi', hi, 'binding', binding)

# verify at hi
pdc = hi
set_dispatch(pdc)
ok = True
for name, coef, limcol in cases:
    if name != 'base':
        et, i = name.split('_'); i = int(i); net[et].at[i, 'in_service'] = False
    fv = flows()
    if name != 'base':
        net[et].at[i, 'in_service'] = True
    for b in coef:
        a, s = coef[b]
        pred = a + s*pdc
        if abs(pred - fv[b]) > 1e-6:
            print('nonlinear!', name, b, pred, fv[b]); ok = False
        if abs(fv[b]) > limits.at[b, limcol] + 1e-6:
            print('violation', name, b, fv[b], limits.at[b, limcol]); ok = False
print('verify ok', ok)
print('answer', hi)
json.dump({'value': round(float(hi), 3)}, open('answer.json','w'))