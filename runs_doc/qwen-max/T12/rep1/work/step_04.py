import pandapower as pp, pandas as pd, numpy as np, networkx as nx, json, copy

net = pp.from_json('network.json')
gens = pd.read_csv('generators.csv')
limits = pd.read_csv('limits.csv')
prof = pd.read_csv('load_profile.csv')['h'].values
P = 157.3
T = len(prof)

# per-bus generation capacity shares
cap_bus = gens.groupby('bus')['p_max_mw'].sum()
total_cap = gens['p_max_mw'].sum()
share = np.zeros(len(net.bus))
for b,c in cap_bus.items(): share[b] = c/total_cap
print('total cap', total_cap)

# base load per bus
load_bus = np.zeros(len(net.bus))
for idx,row in net.load.iterrows():
    if row.in_service: load_bus[int(row.bus)] += row.p_mw
F0 = load_bus.sum()
print('base total load', F0, 'load at bus7', load_bus[7])

def set_case(net, f, p):
    # loads
    for idx,row in net.load.iterrows():
        net.load.at[idx,'p_mw'] = row.p_mw  # placeholder
    # rebuild loads from load_bus*f : easier to reset using original
    return net

orig = pp.from_json('network.json')
def run_case(f, p, outage=None):
    n = copy.deepcopy(orig)
    # set loads: scale each original load by f, add datacenter load at bus 7
    n.load['p_mw'] = orig.load['p_mw']*f
    pp.create_load(n, bus=7, p_mw=p)
    L = F0*f + p
    # dispatch gens and sgens by share of their own capacity
    for idx,row in n.gen.iterrows():
        gid = f'gen_{idx}'
        c = gens.loc[gens.gen_id==gid,'p_max_mw'].values[0]
        n.gen.at[idx,'p_mw'] = c/total_cap*L
    for idx,row in n.sgen.iterrows():
        gid = f'sgen_{idx}'
        c = gens.loc[gens.gen_id==gid,'p_max_mw'].values[0]
        n.sgen.at[idx,'p_mw'] = c/total_cap*L
    # ext_grid balances automatically; its share = 197/total*L
    if outage is not None:
        kind, i = outage
        n[kind].at[i,'in_service'] = False
    pp.rundcpp(n)
    flows = np.concatenate([n.res_line['p_from_mw'].values, n.res_trafo['p_hv_mw'].values])
    return flows, n

# sanity: check ext_grid picks up its share
fl,n = run_case(1.0, 0.0)
print('ext_grid p', n.res_ext_grid.p_mw.values, 'expected', 197/total_cap*F0)

# branch order matches limits.csv?
print(limits.branch_id.tolist())
print('nline', len(net.line), 'ntrafo', len(net.trafo))

# connectivity check for outages
def connected(outage):
    G = nx.Graph()
    G.add_nodes_from(net.bus.index)
    for idx,row in net.line.iterrows():
        if row.in_service and not (outage==('line',idx)):
            G.add_edge(int(row.from_bus), int(row.to_bus))
    for idx,row in net.trafo.iterrows():
        if row.in_service and not (outage==('trafo',idx)):
            G.add_edge(int(row.hv_bus), int(row.lv_bus))
    return nx.is_connected(G)

outages = []
for bid in limits.branch_id:
    kind, i = bid.split('_'); i=int(i)
    outages.append((kind,i))

u = {}; v = {}
u0,v0,_ = run_case(1.0,0.0)
_,v0,n = run_case(0.0,1.0)
u[('base',)] = u0; v[('base',)] = v0
valid = []
for ot in outages:
    if not connected(ot):
        print('islanding outage skipped:', ot); continue
    a,_ = run_case(1.0,0.0,ot)
    b,_ = run_case(0.0,1.0,ot)
    u[ot]=a; v[ot]=b; valid.append(ot)

np.savez('affine.npz', u_base=u0, v_base=v0,
         u_cont=np.array([u[o] for o in valid]), v_cont=np.array([v[o] for o in valid]),
         valid=np.array([f'{k}_{i}' for k,i in valid]))
print('valid contingencies:', len(valid))
print('u_base', np.round(u0,3))
print('v_base', np.round(v0,4))