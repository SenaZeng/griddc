import pandapower as pp, numpy as np, pandas as pd, networkx as nx
from scipy.optimize import linprog
import json, time

# Load data
net0 = pp.from_json('network.json')
gen_df = pd.read_csv('generators.csv')
limits_df = pd.read_csv('limits.csv')
load_profile = pd.read_csv('load_profile.csv')
h = float(load_profile['h'].iloc[0])
print('h', h)

gen_list = gen_df['gen_id'].tolist()
gen_bus = gen_df['bus'].tolist()
gen_pmax = gen_df['p_max_mw'].astype(float).tolist()
n_gen = len(gen_list)
n_bus = net0.bus.shape[0]
print('n_gen', n_gen, 'n_bus', n_bus)

# Background load per bus
load_bus = net0.load.groupby('bus')['p_mw'].sum().reindex(range(n_bus), fill_value=0).values.astype(float)
# h=1 but include
load_bus = load_bus * h
total_load = load_bus.sum()
print('total_load', total_load)

# Limit lookup
normal_limit = {}
emergency_limit = {}
for _, row in limits_df.iterrows():
    normal_limit[row['branch_id']] = float(row['normal_mw'])
    emergency_limit[row['branch_id']] = float(row['emergency_mw'])

# Original branches in ppc order
orig_branches = []
for i in net0.line.index:
    orig_branches.append({'id': f'line_{i}', 'f': int(net0.line.at[i,'from_bus']), 't': int(net0.line.at[i,'to_bus'])})
for i in net0.trafo.index:
    orig_branches.append({'id': f'trafo_{i}', 'f': int(net0.trafo.at[i,'hv_bus']), 't': int(net0.trafo.at[i,'lv_bus'])})
orig_ids = np.array([b['id'] for b in orig_branches])
nbranch = len(orig_branches)

# Connectivity graph
G = nx.MultiGraph()
for idx,b in enumerate(orig_branches):
    G.add_edge(b['f'], b['t'], key=idx)
disconnected = []
for idx,b in enumerate(orig_branches):
    Gc = nx.MultiGraph()
    Gc.add_nodes_from(G.nodes())
    for j,bb in enumerate(orig_branches):
        if j != idx:
            Gc.add_edge(bb['f'], bb['t'], key=j)
    if not nx.is_connected(Gc):
        disconnected.append(idx)
print('disconnected idx', disconnected, [orig_ids[i] for i in disconnected])

def get_H_and_ids(net):
    ppc = net._ppc
    Bbus = ppc['internal']['Bbus'].toarray()
    Bf = ppc['internal']['Bf'].toarray()
    n = Bbus.shape[0]
    ref = int(np.array(ppc['internal']['ref']).ravel()[0])
    nonref = [i for i in range(n) if i != ref]
    Bred = Bbus[np.ix_(nonref, nonref)]
    # H = Bf_nonref @ inv(Bred)
    X = np.linalg.solve(Bred.T, Bf[:, nonref].T).T
    H = np.zeros((Bf.shape[0], n))
    H[:, nonref] = X
    branch_is = ppc['internal']['branch_is'].astype(bool)
    row_ids = orig_ids[branch_is]
    return H, row_ids, ref

# Base H
t0=time.time()
net = pp.from_json('network.json')
pp.rundcpp(net, check_connectivity=False)
H_base, base_row_ids, ref = get_H_and_ids(net)
print('base H', H_base.shape, 'row_ids', len(base_row_ids), 'ref', ref, 'time', time.time()-t0)

# Contingency H
H_dict = {}
for idx in range(nbranch):
    if idx in disconnected:
        continue
    bid = orig_ids[idx]
    net = pp.from_json('network.json')
    if bid.startswith('line_'):
        i = int(bid.split('_')[1])
        net.line.loc[i, 'in_service'] = False
    else:
        i = int(bid.split('_')[1])
        net.trafo.loc[i, 'in_service'] = False
    pp.rundcpp(net, check_connectivity=False)
    H_k, row_ids_k, ref_k = get_H_and_ids(net)
    # verify ref same
    assert ref_k == ref
    H_dict[idx] = {'H': H_k, 'row_ids': row_ids_k}
    if idx % 5 == 0:
        print('case', idx, bid, H_k.shape, 'time', time.time()-t0)
print('built all H', time.time()-t0)

# Save for reuse
np.savez_compressed('ptdf_data.npz',
                    H_base=H_base, base_row_ids=base_row_ids,
                    load_bus=load_bus, total_load=np.array([total_load]),
                    gen_bus=np.array(gen_bus), gen_pmax=np.array(gen_pmax))
# Save H_dict via pickle (row_ids object)
import pickle
with open('ptdf_dict.pkl','wb') as f:
    pickle.dump({'H_dict': {k: {'H': v['H'], 'row_ids': v['row_ids']} for k,v in H_dict.items()},
                 'disconnected': disconnected,
                 'orig_ids': orig_ids.tolist(),
                 'H_base': H_base, 'base_row_ids': base_row_ids}, f)
print('saved')

# Build LP
nvar = 1 + n_gen
c = np.zeros(nvar); c[0] = -1.0
A_eq = np.zeros((1, nvar)); A_eq[0,0] = -1.0; A_eq[0,1:] = 1.0
b_eq = np.array([total_load])
bounds = [(0, None)] + [(0, pmax) for pmax in gen_pmax]

A_ub = []; b_ub = []
def add_flow_constraints(H, row_ids, limits):
    added=0
    for r, bid in enumerate(row_ids):
        h = H[r]
        coeff = np.zeros(nvar)
        # d coeff: -h[bus1]
        coeff[0] = -h[1]
        for j,b in enumerate(gen_bus):
            coeff[1+j] = h[b]
        const = - float(h @ load_bus)
        lim = limits[bid]
        A_ub.append(coeff.copy())
        b_ub.append(lim - const)
        A_ub.append(-coeff.copy())
        b_ub.append(lim + const)
        added += 2
    return added

nbase = add_flow_constraints(H_base, base_row_ids, normal_limit)
print('base constraints', nbase)
for idx, dat in H_dict.items():
    nk = add_flow_constraints(dat['H'], dat['row_ids'], emergency_limit)
    # print(idx, nk)
print('total A_ub rows', len(A_ub))
A_ub = np.array(A_ub); b_ub = np.array(b_ub)
print('A_ub shape', A_ub.shape)

res = linprog(c, A_ub=A_ub, b_ub=b_ub, A_eq=A_eq, b_eq=b_eq, bounds=bounds, method='highs')
print('linprog success', res.success, res.message)
print('objective', -res.fun, 'status', res.status)
x = res.x
d = x[0]; g = x[1:]
print('d', d)
print('sum g', g.sum(), 'total load + d', total_load+d)
print('g min/max', g.min(), g.max())
print('dispatch')
for name, val in zip(gen_list, g):
    print(name, val)

# Save dispatch candidate
dispatch = {name: float(val) for name, val in zip(gen_list, g)}
with open('dispatch_candidate.json','w') as f:
    json.dump(dispatch, f, indent=2)
print('candidate saved')
