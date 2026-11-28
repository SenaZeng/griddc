import json, pandapower as pp, pandas as pd, numpy as np

# =====================
# Solve T07: maximum constant data-centre power under DC normal-state limits.
# =====================
net = pp.from_json('network.json')
gens = pd.read_csv('generators.csv')
limits = pd.read_csv('limits.csv')
profile = pd.read_csv('load_profile.csv')

D_base = float(net.load.p_mw.sum())          # background load at h=1 (MW)
Pmax_total = float(gens.p_max_mw.sum())      # total generator capacity (MW)
BUS_DC = 6

line_lim = limits[limits.branch_id.str.startswith('line_')].copy()
line_lim['idx'] = line_lim.branch_id.str.extract(r'line_(\d+)').astype(int)
line_lim = line_lim.sort_values('idx').reset_index(drop=True)
trafo_lim = limits[limits.branch_id.str.startswith('trafo_')].copy()
trafo_lim['idx'] = trafo_lim.branch_id.str.extract(r'trafo_(\d+)').astype(int)
trafo_lim = trafo_lim.sort_values('idx').reset_index(drop=True)

def run_dc_case(h, Pdc):
    n = pp.from_json('network.json')
    n.gen = n.gen.drop(n.gen.index)
    n.sgen = n.sgen.drop(n.sgen.index)
    n.ext_grid['p_mw'] = 0.0

    n.load['p_mw'] = n.load['p_mw'] * h
    n.load['q_mvar'] = n.load['q_mvar'] * h

    if Pdc != 0.0:
        pp.create_load(n, bus=BUS_DC, p_mw=Pdc, q_mvar=0.0, name='dc')

    total_load = D_base * h + Pdc
    for _, g in gens.iterrows():
        p = float(g.p_max_mw) / Pmax_total * total_load
        pp.create_sgen(n, bus=int(g.bus), p_mw=p, q_mvar=0.0, name=str(g.gen_id))

    pp.rundcpp(n)
    if not n.converged:
        raise RuntimeError('DC power flow did not converge')
    return n

# DC flows are linear in h and Pdc:
#   flow(t, Pdc) = h(t) * flow_base + Pdc * flow_delta
n_base = run_dc_case(1.0, 0.0)
n_delta = run_dc_case(0.0, 1.0)

B = np.concatenate([n_base.res_line.p_from_mw.values[line_lim.idx.values],
                    n_base.res_trafo.p_hv_mw.values[trafo_lim.idx.values]])
D = np.concatenate([n_delta.res_line.p_from_mw.values[line_lim.idx.values],
                    n_delta.res_trafo.p_hv_mw.values[trafo_lim.idx.values]])
L = np.concatenate([line_lim.normal_mw.values, trafo_lim.normal_mw.values])

min_upper = np.inf
max_lower = -np.inf
for h in profile.h.values:
    h = float(h)
    val = h * B
    upper = np.where(D > 1e-12, (L - val) / D, (-L - val) / D)
    lower = np.where(D > 1e-12, (-L - val) / D, (L - val) / D)
    zero_mask = np.abs(D) <= 1e-12
    if np.any(zero_mask & (np.abs(val) > L + 1e-9)):
        raise ValueError('Infeasible: zero-sensitivity branch overloaded')
    upper[zero_mask] = np.inf
    lower[zero_mask] = -np.inf
    min_upper = min(min_upper, float(np.min(upper)))
    max_lower = max(max_lower, float(np.max(lower)))

P_max = min_upper
if P_max < max(max_lower, 0.0):
    raise ValueError('No feasible positive data-centre power')

print(f'D_base      = {D_base:.6f} MW')
print(f'Pmax_total  = {Pmax_total:.6f} MW')
print(f'P_dc_max    = {P_max:.12f} MW')
print(f'lower bound = {max_lower:.12f} MW')

with open('solve.py', 'w', encoding='utf-8') as f:
    f.write('''import json, pandapower as pp, pandas as pd, numpy as np

net = pp.from_json('network.json')
gens = pd.read_csv('generators.csv')
limits = pd.read_csv('limits.csv')
profile = pd.read_csv('load_profile.csv')

D_base = float(net.load.p_mw.sum())
Pmax_total = float(gens.p_max_mw.sum())
BUS_DC = 6

line_lim = limits[limits.branch_id.str.startswith('line_')].copy()
line_lim['idx'] = line_lim.branch_id.str.extract(r'line_(\\d+)').astype(int)
line_lim = line_lim.sort_values('idx').reset_index(drop=True)
trafo_lim = limits[limits.branch_id.str.startswith('trafo_')].copy()
trafo_lim['idx'] = trafo_lim.branch_id.str.extract(r'trafo_(\\d+)').astype(int)
trafo_lim = trafo_lim.sort_values('idx').reset_index(drop=True)

def run_dc_case(h, Pdc):
    n = pp.from_json('network.json')
    n.gen = n.gen.drop(n.gen.index)
    n.sgen = n.sgen.drop(n.sgen.index)
    n.ext_grid['p_mw'] = 0.0
    n.load['p_mw'] = n.load['p_mw'] * h
    n.load['q_mvar'] = n.load['q_mvar'] * h
    if Pdc != 0.0:
        pp.create_load(n, bus=BUS_DC, p_mw=Pdc, q_mvar=0.0, name='dc')
    total_load = D_base * h + Pdc
    for _, g in gens.iterrows():
        p = float(g.p_max_mw) / Pmax_total * total_load
        pp.create_sgen(n, bus=int(g.bus), p_mw=p, q_mvar=0.0, name=str(g.gen_id))
    pp.rundcpp(n)
    if not n.converged:
        raise RuntimeError('DC power flow did not converge')
    return n

n_base = run_dc_case(1.0, 0.0)
n_delta = run_dc_case(0.0, 1.0)

B = np.concatenate([n_base.res_line.p_from_mw.values[line_lim.idx.values],
                    n_base.res_trafo.p_hv_mw.values[trafo_lim.idx.values]])
D = np.concatenate([n_delta.res_line.p_from_mw.values[line_lim.idx.values],
                    n_delta.res_trafo.p_hv_mw.values[trafo_lim.idx.values]])
L = np.concatenate([line_lim.normal_mw.values, trafo_lim.normal_mw.values])

min_upper = np.inf
max_lower = -np.inf
for h in profile.h.values:
    h = float(h)
    val = h * B
    upper = np.where(D > 1e-12, (L - val) / D, (-L - val) / D)
    lower = np.where(D > 1e-12, (-L - val) / D, (L - val) / D)
    zero_mask = np.abs(D) <= 1e-12
    if np.any(zero_mask & (np.abs(val) > L + 1e-9)):
        raise ValueError('Infeasible: zero-sensitivity branch overloaded')
    upper[zero_mask] = np.inf
    lower[zero_mask] = -np.inf
    min_upper = min(min_upper, float(np.min(upper)))
    max_lower = max(max_lower, float(np.max(lower)))

P_max = min_upper
if P_max < max(max_lower, 0.0):
    raise ValueError('No feasible positive data-centre power')

with open('answer.json', 'w', encoding='utf-8') as f:
    json.dump({'value': P_max}, f)
''')

with open('answer.json', 'w', encoding='utf-8') as f:
    json.dump({'value': P_max}, f)
print('wrote solve.py and answer.json')
print(open('answer.json').read())
