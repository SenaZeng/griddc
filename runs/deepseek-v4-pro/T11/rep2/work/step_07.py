import pandapower as pp, pandas as pd, numpy as np, networkx as nx, json, warnings, time
warnings.filterwarnings('ignore')
net = pp.from_json('network.json')
gens = pd.read_csv('generators.csv')
limits = pd.read_csv('limits.csv')
load_profile = pd.read_csv('load_profile.csv')
base_total = float(net.load.p_mw.sum())
total_max = float(gens.p_max_mw.sum())
base_loads = net.load.p_mw.copy()
base_by_bus = net.load.groupby('bus')['p_mw'].sum().to_dict()

# list branches: line indices and trafo indices
line_indices = list(range(len(net.line)))
trafo_indices = list(range(len(net.trafo)))
n_br = len(line_indices)+len(trafo_indices)
print('n_br', n_br)

def set_case(net, h, q):
    S = h*base_total + q
    alpha = S/total_max
    net.gen.p_mw = net.gen.max_p_mw * alpha
    net.sgen.p_mw = net.sgen.max_p_mw * alpha
    net.load.p_mw = base_loads * h
    mask = net.load.bus == 6
    if mask.any():
        net.load.loc[mask, 'p_mw'] += q / mask.sum()
    return net

def get_flows(net):
    pp.rundcpp(net, trafo_model='pi', calculate_voltage_angles=True, init='flat')
    fl = net.res_line.p_from_mw.values.astype(float)
    ft = net.res_trafo.p_hv_mw.values.astype(float)
    return np.concatenate([fl, ft])

def graph_connected(net):
    G = nx.Graph()
    G.add_nodes_from(range(len(net.bus)))
    in_lines = net.line[net.line.in_service]
    for _, row in in_lines.iterrows():
        G.add_edge(int(row.from_bus), int(row.to_bus))
    in_trafos = net.trafo[net.trafo.in_service]
    for _, row in in_trafos.iterrows():
        G.add_edge(int(row.hv_bus), int(row.lv_bus))
    return nx.is_connected(G)

# base coefficients
set_case(net, 1.0, 0.0)
f0_base = get_flows(net)
set_case(net, 1.0, 1.0)
f1_base = get_flows(net)
slope_base = f1_base - f0_base
print('base f0 max', np.abs(f0_base).max(), 'slope max', np.abs(slope_base).max())

# test linearity q=100
set_case(net, 1.0, 100.0)
f100 = get_flows(net)
pred = f0_base + 100*slope_base
print('linearity max err', np.abs(f100-pred).max())

# loop outages
records = []
for br_type in ['line','trafo']:
    indices = line_indices if br_type=='line' else trafo_indices
    for idx in indices:
        table = net.line if br_type=='line' else net.trafo
        table.at[idx, 'in_service'] = False
        rec = {'type':br_type, 'idx':idx, 'connected':False}
        if graph_connected(net):
            rec['connected'] = True
            set_case(net, 1.0, 0.0)
            f0 = get_flows(net)
            set_case(net, 1.0, 1.0)
            f1 = get_flows(net)
            rec['f0'] = f0
            rec['slope'] = f1 - f0
        else:
            rec['f0'] = None
            rec['slope'] = None
        records.append(rec)
        table.at[idx, 'in_service'] = True

print('connected outages', sum(r['connected'] for r in records))
print('skipped', sum(not r['connected'] for r in records))
for r in records:
    if not r['connected']:
        print('skip', r['type'], r['idx'])

# Save coefficients
np.savez_compressed('flow_coeffs.npz',
    base_f0=f0_base, base_slope=slope_base,
    types=np.array([r['type'] for r in records]),
    idxs=np.array([r['idx'] for r in records]),
    connected=np.array([r['connected'] for r in records]),
    # store f0 and slope only for connected; zeros otherwise
    out_f0=np.array([r['f0'] if r['connected'] else np.zeros(n_br) for r in records]),
    out_slope=np.array([r['slope'] if r['connected'] else np.zeros(n_br) for r in records]))
# Also save limits arrays
np.savez_compressed('limits_arrays.npz', normal=limits.normal_mw.values, emergency=limits.emergency_mw.values)
print('saved')
