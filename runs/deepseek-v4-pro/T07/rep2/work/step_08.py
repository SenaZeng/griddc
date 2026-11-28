import pandapower as pp, pandas as pd, numpy as np, json

net = pp.from_json('network.json')
gens = pd.read_csv('generators.csv')
limits = pd.read_csv('limits.csv')
profile = pd.read_csv('load_profile.csv')

D_base = net.load.p_mw.sum()
Pmax_total = gens.p_max_mw.sum()

def run_case(h, Pdc):
    n = pp.from_json('network.json')
    n.gen = n.gen.drop(n.gen.index)
    n.sgen = n.sgen.drop(n.sgen.index)
    n.ext_grid['p_mw'] = 0.0
    n.load['p_mw'] = n.load['p_mw'] * h
    n.load['q_mvar'] = n.load['q_mvar'] * h
    if Pdc != 0:
        pp.create_load(n, bus=6, p_mw=Pdc, q_mvar=0, name='dc')
    total_load = D_base * h + Pdc
    for _, g in gens.iterrows():
        p = g.p_max_mw / Pmax_total * total_load
        pp.create_sgen(n, bus=int(g.bus), p_mw=p, q_mvar=0, name=str(g.gen_id))
    pp.rundcpp(n)
    return n

n_base = run_case(1.0, 0.0)
n_delta = run_case(0.0, 1.0)

# Build arrays according to limits.csv branch order
line_base = n_base.res_line.p_from_mw.values.copy()  # index 0..32
line_delta = n_delta.res_line.p_from_mw.values.copy()
trafo_base = n_base.res_trafo.p_hv_mw.values.copy()
trafo_delta = n_delta.res_trafo.p_hv_mw.values.copy()

# Check branch_id ordering
limit_line = limits[limits.branch_id.str.startswith('line_')].copy()
limit_trafo = limits[limits.branch_id.str.startswith('trafo_')].copy()
limit_line['idx'] = limit_line.branch_id.str.extract(r'line_(\d+)').astype(int)
limit_trafo['idx'] = limit_trafo.branch_id.str.extract(r'trafo_(\d+)').astype(int)
limit_line = limit_line.sort_values('idx').reset_index(drop=True)
limit_trafo = limit_trafo.sort_values('idx').reset_index(drop=True)
print(limit_line[['branch_id','idx','normal_mw']].head(), limit_line[['branch_id','idx','normal_mw']].tail())
print(limit_trafo)

B = np.concatenate([line_base[limit_line.idx.values], trafo_base[limit_trafo.idx.values]])
D = np.concatenate([line_delta[limit_line.idx.values], trafo_delta[limit_trafo.idx.values]])
L = np.concatenate([limit_line.normal_mw.values, limit_trafo.normal_mw.values])
branch_ids = np.concatenate([limit_line.branch_id.values, limit_trafo.branch_id.values])
print('base flow range', B.min(), B.max())
print('delta flow range', D.min(), D.max())
print('num branches', len(B), 'num hours', len(profile))

# compute feasibility for each h as 1D interval intersection
h_arr = profile.h.values.astype(float)
best_P = np.inf
worst_lb = -np.inf
binding = None
for h in h_arr:
    for b_idx in range(len(B)):
        b = B[b_idx]; d = D[b_idx]; l = L[b_idx]
        val = h*b
        if abs(d) < 1e-12:
            if abs(val) > l + 1e-9:
                print('infeasible zero delta', branch_ids[b_idx], h, val, l)
                raise SystemExit
            continue
        if d > 0:
            ub = (l - val)/d
            lb = (-l - val)/d
        else:
            ub = (-l - val)/d
            lb = (l - val)/d
        if ub < best_P:
            best_P = ub
            binding = (h, b_idx, branch_ids[b_idx], b, d, l, val, 'ub')
        if lb > worst_lb:
            worst_lb = lb
            binding_lb = (h, b_idx, branch_ids[b_idx], b, d, l, val, 'lb')

print('min upper bound (max P) =', best_P)
print('max lower bound =', worst_lb)
print('binding ub:', binding)
print('binding lb:', binding_lb)
print('feasible P max =', best_P if best_P >= max(0, worst_lb) else 'no feasible')
print('check max lower < min upper:', worst_lb <= best_P)

# round? answer maybe float
print('P max', float(best_P))
# Check actual at P=best_P for all hours maybe max violation
P = float(best_P)
max_viol = 0
worst = None
for h in h_arr:
    for b_idx in range(len(B)):
        flow = h*B[b_idx] + P*D[b_idx]
        viol = abs(flow) - L[b_idx]
        if viol > max_viol:
            max_viol = viol
            worst = (h, branch_ids[b_idx], flow, L[b_idx], B[b_idx], D[b_idx])
print('max violation at P max', max_viol, worst)
