import pandapower as pp, pandas as pd, numpy as np, json

net = pp.from_json('network.json')
gens = pd.read_csv('generators.csv')
limits = pd.read_csv('limits.csv')
profile = pd.read_csv('load_profile.csv')
D_base = net.load.p_mw.sum()
Pmax_total = gens.p_max_mw.sum()
P = 232.4398792270531

limit_line = limits[limits.branch_id.str.startswith('line_')].copy()
limit_line['idx'] = limit_line.branch_id.str.extract(r'line_(\d+)').astype(int)
limit_line = limit_line.sort_values('idx').reset_index(drop=True)
limit_trafo = limits[limits.branch_id.str.startswith('trafo_')].copy()
limit_trafo['idx'] = limit_trafo.branch_id.str.extract(r'trafo_(\d+)').astype(int)
limit_trafo = limit_trafo.sort_values('idx').reset_index(drop=True)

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

max_viol = 0; worst = None; max_ext = 0
for _, row in profile.iterrows():
    h = float(row.h)
    n = run_case(h, P)
    line_flows = n.res_line.p_from_mw.values[limit_line.idx.values]
    trafo_flows = n.res_trafo.p_hv_mw.values[limit_trafo.idx.values]
    flows = np.concatenate([line_flows, trafo_flows])
    L = np.concatenate([limit_line.normal_mw.values, limit_trafo.normal_mw.values])
    ids = np.concatenate([limit_line.branch_id.values, limit_trafo.branch_id.values])
    viol = np.abs(flows) - L
    idx = np.argmax(viol)
    if viol[idx] > max_viol:
        max_viol = viol[idx]; worst = (row.hour, h, ids[idx], flows[idx], L[idx])
    ext = abs(n.res_ext_grid.p_mw.values).max()
    max_ext = max(max_ext, ext)
print('P', P)
print('max violation', max_viol, 'worst', worst)
print('max ext_grid abs', max_ext)
