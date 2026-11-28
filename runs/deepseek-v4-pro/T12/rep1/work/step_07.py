import pandapower as pp, pandas as pd, numpy as np, networkx as nx, json, time, os
import warnings
warnings.filterwarnings('ignore')

t0=time.time()
net0 = pp.from_json('network.json')
gens = pd.read_csv('generators.csv')
load0 = net0.load.groupby('bus')['p_mw'].sum()
S = gens.p_max_mw.sum()
limits = pd.read_csv('limits.csv')

def build_net(exclude=None):
    net = pp.create_empty_network()
    for _, b in net0.bus.iterrows():
        pp.create_bus(net, vn_kv=b.vn_kv, name=b.name)
    for idx, l in net0.line.iterrows():
        if exclude is not None and exclude == ('line', idx):
            continue
        pp.create_line_from_parameters(net, from_bus=int(l.from_bus), to_bus=int(l.to_bus), length_km=float(l.length_km),
                                       r_ohm_per_km=float(l.r_ohm_per_km), x_ohm_per_km=float(l.x_ohm_per_km),
                                       c_nf_per_km=float(l.c_nf_per_km), max_i_ka=float(l.max_i_ka),
                                       index=int(idx))
    for idx, t in net0.trafo.iterrows():
        if exclude is not None and exclude == ('trafo', idx):
            continue
        pp.create_transformer_from_parameters(net, hv_bus=int(t.hv_bus), lv_bus=int(t.lv_bus), sn_mva=float(t.sn_mva),
                                              vn_hv_kv=float(t.vn_hv_kv), vn_lv_kv=float(t.vn_lv_kv),
                                              vk_percent=float(t.vk_percent), vkr_percent=float(t.vkr_percent),
                                              pfe_kw=float(t.pfe_kw), i0_percent=float(t.i0_percent),
                                              shift_degree=float(t.shift_degree),
                                              index=int(idx))
    pp.create_ext_grid(net, bus=12, vm_pu=1.0, va_degree=0.0, max_p_mw=1e9, min_p_mw=-1e9, max_q_mvar=1e9, min_q_mvar=-1e9)
    return net

def set_case(net, h, q):
    total_load = load0.sum()*h + q
    net.load.drop(net.load.index, inplace=True)
    net.gen.drop(net.gen.index, inplace=True)
    net.sgen.drop(net.sgen.index, inplace=True)
    for b, p in load0.items():
        if p == 0: continue
        pp.create_load(net, bus=int(b), p_mw=float(p)*h, controllable=False)
    if q != 0:
        pp.create_load(net, bus=7, p_mw=q, controllable=False)
    gen_bus = gens.groupby('bus')['p_max_mw'].sum()
    for b, pmax in gen_bus.items():
        pg = pmax * total_load / S
        if pg != 0:
            pp.create_gen(net, bus=int(b), p_mw=float(pg), controllable=False)
    return net

def run_case(exclude=None, h=1.0, q=0.0):
    net = build_net(exclude)
    set_case(net, h, q)
    pp.rundcpp(net, check_connectivity=False, init='flat')
    return net

def get_flow(net, branch_id):
    typ, idx = branch_id.split('_')
    idx = int(idx)
    if typ == 'line':
        if idx not in net.res_line.index:
            return None
        return float(net.res_line.loc[idx, 'p_from_mw'])
    else:
        if idx not in net.res_trafo.index:
            return None
        return float(net.res_trafo.loc[idx, 'p_hv_mw'])

# Build list of branches from limits
branches = list(limits.branch_id)
branch_type_index = [(b.split('_')[0], int(b.split('_')[1])) for b in branches]

# connectivity function
def is_connected(exclude=None):
    G = nx.Graph()
    G.add_nodes_from(range(len(net0.bus)))
    for idx, l in net0.line.iterrows():
        if exclude is not None and exclude == ('line', idx):
            continue
        G.add_edge(int(l.from_bus), int(l.to_bus))
    for idx, t in net0.trafo.iterrows():
        if exclude is not None and exclude == ('trafo', idx):
            continue
        G.add_edge(int(t.hv_bus), int(t.lv_bus))
    return nx.is_connected(G)

cases = [('normal', None)]
for b in branches:
    typ, idx = b.split('_')
    cases.append((b, (typ, int(idx))))

# For each case, run h=1,q=0 and h=0,q=1. Store beta, alpha for branches present.
records = {}  # case -> {branch: {'alpha':, 'beta':}}
for case_name, exclude in cases:
    if case_name != 'normal':
        if not is_connected(exclude):
            records[case_name] = None
            print('skip disconnected', case_name, flush=True)
            continue
    net_beta = run_case(exclude=exclude, h=1.0, q=0.0)
    net_alpha = run_case(exclude=exclude, h=0.0, q=1.0)
    rec = {}
    for bid in branches:
        typ, idx = branch_type_index[branches.index(bid)]
        if exclude is not None and (typ, idx) == exclude:
            continue  # outaged branch has no flow
        fb = get_flow(net_beta, bid)
        fa = get_flow(net_alpha, bid)
        if fb is None or fa is None:
            continue
        rec[bid] = {'alpha': fa, 'beta': fb}
    records[case_name] = rec
    print('case', case_name, 'branches', len(rec), 'time', time.time()-t0, flush=True)

# Save
with open('flow_coeffs.json','w') as f:
    json.dump(records, f)
print('saved', len(records), 'connected cases', sum(1 for v in records.values() if v is not None))
print('total time', time.time()-t0)
