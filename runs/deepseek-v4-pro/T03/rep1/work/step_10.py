import pandapower as pp
import pandas as pd
import numpy as np
import networkx as nx
import json, copy, warnings
warnings.filterwarnings('ignore')

# Load data
gen_df = pd.read_csv('generators.csv')
lim_df = pd.read_csv('limits.csv')
net0 = pp.from_json('network.json')
base_load_total = float(net0.load.p_mw.sum())
total_max = float(gen_df.p_max_mw.sum())
print('base_load_total', base_load_total, 'total_max', total_max, 'slack upper', total_max-base_load_total)

# Branch list order matching limits.csv
line_ids = list(lim_df[lim_df.branch_id.str.startswith('line_')].branch_id)
trafo_ids = list(lim_df[lim_df.branch_id.str.startswith('trafo_')].branch_id)
print('num lines', len(line_ids), 'num trafos', len(trafo_ids), 'total branches', len(lim_df))

# map branch_id to type/index
branches = []
for bid in lim_df.branch_id:
    if bid.startswith('line_'):
        branches.append(('line', int(bid.split('_')[1])))
    elif bid.startswith('trafo_'):
        branches.append(('trafo', int(bid.split('_')[1])))
    else:
        raise ValueError(bid)
print('branches', branches[:5], branches[-5:])

# Build graph of all buses with all branches (line and trafo)
def build_graph(net):
    G = nx.Graph()
    G.add_nodes_from(net.bus.index.tolist())
    edges = []
    for idx, row in net.line.iterrows():
        if row.in_service:
            edges.append((int(row.from_bus), int(row.to_bus), ('line', idx)))
    for idx, row in net.trafo.iterrows():
        if row.in_service:
            edges.append((int(row.hv_bus), int(row.lv_bus), ('trafo', idx)))
    G.add_edges_from((u,v) for u,v,_ in edges)
    return G, edges

G_base, all_edges = build_graph(net0)
print('base connected?', nx.is_connected(G_base), 'components', nx.number_connected_components(G_base))

# Precompute for each branch whether removal disconnects
removed_conn = []
for btyp, bidx in branches:
    G = G_base.copy()
    # find edge matching type and idx
    for u,v,e in all_edges:
        if e == (btyp,bidx):
            G.remove_edge(u,v)
            break
    rem_connected = nx.is_connected(G)
    removed_conn.append(rem_connected)
    if not rem_connected:
        print('removing', btyp, bidx, 'disconnects')

# Function to build net for a given datacenter x, with all generation as fixed sgens and zero slack
def build_net(x):
    net = pp.from_json('network.json')
    # Clear existing generation elements and costs
    net.gen = net.gen.iloc[0:0].copy()
    net.sgen = net.sgen.iloc[0:0].copy()
    net.ext_grid = net.ext_grid.iloc[0:0].copy()
    net.poly_cost = net.poly_cost.iloc[0:0].copy()
    # Add data center load at bus 1 if x != 0 (avoid tiny extra if zero)
    if x != 0:
        pp.create_load(net, bus=1, p_mw=x, q_mvar=0, name='datacenter', in_service=True)
    total_load = base_load_total + x
    # Add all generation from generators.csv as fixed sgens
    for _, r in gen_df.iterrows():
        pp.create_sgen(net, bus=int(r.bus), p_mw=float(r.p_max_mw)*total_load/total_max,
                       q_mvar=0, name=str(r.gen_id), controllable=False, in_service=True)
    # Add zero-injection reference ext_grid (not a generation in our rule; max/min 0)
    pp.create_ext_grid(net, bus=12, vm_pu=1.0, va_degree=0,
                       min_p_mw=0.0, max_p_mw=0.0, slack_weight=1.0, in_service=True)
    return net

# Extract branch flows in branch_id order as p_from (or p_hv for trafo)
def extract_flows(net):
    flows = {}
    for bid, (btyp, bidx) in zip(lim_df.branch_id, branches):
        if btyp == 'line':
            if bidx in net.res_line.index:
                flows[bid] = float(net.res_line.at[bidx,'p_from_mw'])
            else:
                flows[bid] = np.nan
        else:
            if bidx in net.res_trafo.index:
                flows[bid] = float(net.res_trafo.at[bidx,'p_hv_mw'])
            else:
                flows[bid] = np.nan
    return flows

def run_topology(net, outage=None):
    """Run DC PF on net with optionally one branch out. Return flows dict or None if skipped/error."""
    # set outage out if given
    if outage is not None:
        btyp, bidx = outage
        if btyp == 'line':
            net.line.at[bidx, 'in_service'] = False
        else:
            net.trafo.at[bidx, 'in_service'] = False
    try:
        pp.rundcpp(net, trafo_model='t', check_connectivity=False, init='flat')
        flows = extract_flows(net)
        return flows
    except Exception as e:
        print('PF error for outage', outage, ':', type(e).__name__, e)
        return None
    finally:
        if outage is not None:
            btyp, bidx = outage
            if btyp == 'line':
                net.line.at[bidx, 'in_service'] = True
            else:
                net.trafo.at[bidx, 'in_service'] = True

# Compute flows at x=0 and x=1 for base and each connected outage topology
x0, x1 = 0.0, 1.0
net_x0 = build_net(x0)
net_x1 = build_net(x1)

# base flows
flows_base0 = run_topology(net_x0)
flows_base1 = run_topology(net_x1)
print('base run ok?', flows_base0 is not None, flows_base1 is not None)

# store for each topology: dict branch -> flow at x0 and x1
topo_flows = {}
topo_flows['base'] = {'x0': flows_base0, 'x1': flows_base1}

for i, (btyp, bidx) in enumerate(branches):
    if not removed_conn[i]:
        print('skip disconnected outage', branches[i])
        topo_flows[i] = None
        continue
    # For each x, need fresh net? We can use same net_x0/net_x1 toggling and restoring. They are currently base in_service.
    f0 = run_topology(net_x0, outage=(btyp,bidx))
    f1 = run_topology(net_x1, outage=(btyp,bidx))
    topo_flows[i] = {'x0': f0, 'x1': f1}
    if f0 is None or f1 is None:
        print('PF failed for outage', btyp, bidx)

print('done computing topologies')

# Now derive feasible x interval
low = 0.0
high = total_max - base_load_total  # generation capacity upper bound
print('initial interval [', low, ',', high, ']')

constraints = []
# Normal state: all branches, normal limits
for bid, (btyp,bidx) in zip(lim_df.branch_id, branches):
    a = flows_base0[bid]
    b = flows_base1[bid] - a
    c = float(lim_df.loc[lim_df.branch_id==bid, 'normal_mw'].iloc[0])
    constraints.append((bid, 'base', a, b, c))

# N-1 states: outage i, remaining branches j!=i, emergency limit of j
for i, (btyp,bidx) in enumerate(branches):
    if topo_flows[i] is None:
        continue
    f0 = topo_flows[i]['x0']; f1 = topo_flows[i]['x1']
    for j, (bidj, (btypj,bidxj)) in enumerate(zip(lim_df.branch_id, branches)):
        if j == i:
            continue
        a = f0[bidj]
        b = f1[bidj] - a
        c = float(lim_df.loc[lim_df.branch_id==bidj, 'emergency_mw'].iloc[0])
        constraints.append((bidj, f'out_{branches[i]}', a, b, c))

print('total constraints', len(constraints))
# Update interval
violated_at_high = []
for bid, label, a, b, c in constraints:
    if np.isnan(a) or np.isnan(b):
        print('NaN in constraint', label, bid); continue
    # Solve |a + b x| <= c
    if abs(b) < 1e-12:
        if abs(a) > c + 1e-8:
            print('infeasible constant constraint', label, bid, 'a', a, 'c', c)
            low = np.inf
            break
        continue
    x1 = (c - a) / b
    x2 = (-c - a) / b
    lo = min(x1, x2)
    hi = max(x1, x2)
    if lo > low: low = lo
    if hi < high: high = hi

print('feasible interval after all constraints [', low, ',', high, ']')
if low > high + 1e-7:
    print('INFEASIBLE at x=0?')
else:
    xmax = max(0.0, min(high, total_max - base_load_total))
    print('candidate xmax', xmax)

# Verify candidate by direct PF at candidate and check all constraints exactly
x_cand = high if np.isfinite(high) and high >= 0 else None
if x_cand is not None:
    net_c = build_net(x_cand)
    flows_c_base = run_topology(net_c)
    max_viol = 0.0
    for bid, (btyp,bidx) in zip(lim_df.branch_id, branches):
        c = float(lim_df.loc[lim_df.branch_id==bid,'normal_mw'].iloc[0])
        f = flows_c_base[bid]
        viol = abs(f) - c
        if viol > max_viol: max_viol = viol
        if viol > 1e-6:
            print('BASE VIOL', bid, f, c, viol)
    print('base max violation at candidate:', max_viol)
    n1_viol = 0.0
    for i,(btyp,bidx) in enumerate(branches):
        if not removed_conn[i]: continue
        fc = run_topology(net_c, outage=(btyp,bidx))
        if fc is None: continue
        for j,(bidj,_) in enumerate(zip(lim_df.branch_id,branches)):
            if j==i: continue
            c = float(lim_df.loc[lim_df.branch_id==bidj,'emergency_mw'].iloc[0])
            f = fc[bidj]
            viol = abs(f)-c
            if viol > n1_viol: n1_viol=viol
            if viol > 1e-5:
                print('N-1 VIOL', 'outage', btyp,bidx, 'branch', bidj, f, c, viol)
    print('n-1 max violation at candidate:', n1_viol)
    # Also verify x slightly higher violates
    eps = 1e-4
    net_hi = build_net(x_cand+eps)
    flows_hi = run_topology(net_hi)
    # check all constraints for x_cand+eps using linear predictions and direct maybe
    violations_hi = []
    for bid, label, a,b,c in constraints:
        f = a + b*(x_cand+eps)
        viol = abs(f)-c
        if viol > 1e-7:
            violations_hi.append((label,bid,viol))
    print('number of predicted violations at cand+1e-4:', len(violations_hi))
    if violations_hi[:5]:
        print(violations_hi[:5])

# Save candidate
ans = {'value': float(x_cand)} if x_cand is not None else {'value': None}
print('answer', ans)
with open('answer.json','w') as f:
    json.dump(ans, f)
