import pandapower as pp
import pandas as pd
import numpy as np
import json, warnings
warnings.filterwarnings('ignore')

net = pp.from_json('network.json')
orig_load = net.load.p_mw.copy()
P0 = orig_load.sum()
gens = pd.read_csv('generators.csv')
limits = pd.read_csv('limits.csv')
lp = pd.read_csv('load_profile.csv')
Pmax = gens.p_max_mw.sum()
print('Pmax', Pmax, 'P0', P0)

# verify gen/sgen index mappings
for _, r in gens.iterrows():
    if r.gen_id.startswith('gen_'):
        idx = int(r.gen_id.split('_')[1])
        assert net.gen.loc[idx, 'bus'] == r.bus
        assert abs(net.gen.loc[idx, 'max_p_mw'] - r.p_max_mw) < 1e-9
    elif r.gen_id.startswith('sgen_'):
        idx = int(r.gen_id.split('_')[1])
        assert net.sgen.loc[idx, 'bus'] == r.bus
        assert abs(net.sgen.loc[idx, 'max_p_mw'] - r.p_max_mw) < 1e-9
    elif r.gen_id.startswith('ext_grid_'):
        assert net.ext_grid.loc[0, 'bus'] == r.bus
        assert abs(net.ext_grid.loc[0, 'max_p_mw'] - r.p_max_mw) < 1e-9

def set_generation(alpha):
    for _, r in gens.iterrows():
        p = r.p_max_mw * alpha
        if r.gen_id.startswith('gen_'):
            idx = int(r.gen_id.split('_')[1])
            net.gen.loc[idx, 'p_mw'] = p
        elif r.gen_id.startswith('sgen_'):
            idx = int(r.gen_id.split('_')[1])
            net.sgen.loc[idx, 'p_mw'] = p
        elif r.gen_id.startswith('ext_grid_'):
            # ext_grid is the slack; its output will equal p if gen+sgen is set
            # to total load minus this share.
            pass

def flows(h, D):
    net.load.p_mw = orig_load * h
    net.load.loc[net.load.bus == 6, 'p_mw'] += D
    total = P0 * h + D
    alpha = total / Pmax
    set_generation(alpha)
    pp.rundcpp(net, check_connectivity=False)
    fl = np.concatenate([net.res_line.p_from_mw.values, net.res_trafo.p_hv_mw.values])
    return fl, net.res_ext_grid.p_mw.values[0]

# sensitivity
sens, _ = flows(0.0, 1.0)
L = limits.normal_mw.values
best = np.inf
info = None
for _, row in lp.iterrows():
    h = row.h
    b, slack0 = flows(h, 0.0)
    d = np.inf
    bi = None
    for i in range(len(L)):
        s = sens[i]
        if s > 1e-12:
            cand = (L[i] - b[i]) / s
        elif s < -1e-12:
            cand = (-L[i] - b[i]) / s
        else:
            continue
        if cand < d:
            d = cand
            bi = i
    # generation capacity upper bound
    d = min(d, Pmax - h * P0)
    if d < best:
        best = d
        info = (int(row.hour), float(h), bi, d)
print('best', repr(best), 'info', info)

# validation
violations = []
for _, row in lp.iterrows():
    h = row.h
    fl, sl = flows(h, best)
    v = np.max(np.abs(fl) - L)
    if v > 1e-7:
        violations.append((int(row.hour), float(v)))
    # generation bounds
    total = P0*h + best
    alpha = total/Pmax
    if alpha > 1+1e-9 or alpha < -1e-9:
        violations.append(('alpha', alpha))
print('num violations', len(violations), violations[:5])
print('binding check', info)
# write answer
with open('answer.json','w') as f:
    json.dump({'value': float(best)}, f)
print(open('answer.json').read())
