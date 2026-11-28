import json, pandapower as pp, pandas as pd, numpy as np

# ========== read data ==========
net = pp.from_json('network.json')
gens = pd.read_csv('generators.csv')
limits = pd.read_csv('limits.csv')
profile = pd.read_csv('load_profile.csv')

D_base = float(net.load.p_mw.sum())
Pmax_total = float(gens.p_max_mw.sum())
BUS_DC = 6

# Parse limits in branch-index order given by line_ / trafo_ ids
line_lim = limits[limits.branch_id.str.startswith('line_')].copy()
line_lim['idx'] = line_lim.branch_id.str.extract(r'line_(\d+)').astype(int)
line_lim = line_lim.sort_values('idx').reset_index(drop=True)
trafo_lim = limits[limits.branch_id.str.startswith('trafo_')].copy()
trafo_lim['idx'] = trafo_lim.branch_id.str.extract(r'trafo_(\d+)').astype(int)
trafo_lim = trafo_lim.sort_values('idx').reset_index(drop=True)

# ========== DC-flow setup ==========
def run_dc_case(h, Pdc):
    n = pp.from_json('network.json')
    # Do not use the original generator schedule. Keep one ext_grid as reference only.
    n.gen = n.gen.drop(n.gen.index)
    n.sgen = n.sgen.drop(n.sgen.index)
    n.ext_grid['p_mw'] = 0.0

    # Background loads: network.json contains h=1 values
    n.load['p_mw'] = n.load['p_mw'] * h
    n.load['q_mvar'] = n.load['q_mvar'] * h

    # Data centre at bus 6 (pandapower bus index)
    if Pdc != 0.0:
        pp.create_load(n, bus=BUS_DC, p_mw=Pdc, q_mvar=0.0, name='dc')

    # Rule A dispatch
    total_load = D_base * h + Pdc
    for _, g in gens.iterrows():
        p = float(g.p_max_mw) / Pmax_total * total_load
        pp.create_sgen(n, bus=int(g.bus), p_mw=p, q_mvar=0.0, name=str(g.gen_id))

    pp.rundcpp(n)
    if not n.converged:
        raise RuntimeError('DC power flow did not converge')
    return n

# DC flows are linear in (h, Pdc).  Compute two basis solutions:
#   base:  h = 1, Pdc = 0
#   delta: h = 0, Pdc = 1
n_base = run_dc_case(1.0, 0.0)
n_delta = run_dc_case(0.0, 1.0)

line_base = n_base.res_line.p_from_mw.values
line_delta = n_delta.res_line.p_from_mw.values
trafo_base = n_base.res_trafo.p_hv_mw.values
trafo_delta = n_delta.res_trafo.p_hv_mw.values

B = np.concatenate([line_base[line_lim.idx.values], trafo_base[trafo_lim.idx.values]])
D = np.concatenate([line_delta[line_lim.idx.values], trafo_delta[trafo_lim.idx.values]])
L = np.concatenate([line_lim.normal_mw.values, trafo_lim.normal_mw.values])

# For every hour h and branch b:  |h*B_b + P*D_b| <= L_b
# Intersect the resulting intervals for P.
min_upper = np.inf
max_lower = -np.inf
for h in profile.h.values:
    h = float(h)
    val = h * B
    with np.errstate(divide='ignore', invalid='ignore'):
        upper = np.where(D > 1e-12, (L - val) / D, (-L - val) / D)
        lower = np.where(D > 1e-12, (-L - val) / D, (L - val) / D)
    # For D == 0, the interval is unconstrained if |h*B| <= L, otherwise infeasible.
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

print(f'D_base       = {D_base:.6f} MW')
print(f'Pmax_total   = {Pmax_total:.6f} MW')
print(f'P_dc_max     = {P_max:.12f} MW')
print(f'lower bound  = {max_lower:.12f} MW')

with open('answer.json', 'w', encoding='utf-8') as f:
    json.dump({'value': P_max}, f)
print('wrote answer.json')
