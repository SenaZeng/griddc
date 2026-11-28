import pandapower as pp, pandas as pd, numpy as np, networkx as nx, json, copy

net0 = pp.from_json('network.json')
gens = pd.read_csv('generators.csv')
limits = pd.read_csv('limits.csv')
prof = pd.read_csv('load_profile.csv')
P = 158.4; T = 168
cap_total = gens.p_max_mw.sum()
base_load = net0.load.p_mw.copy()
Lbase = base_load.sum()
print('cap_total', cap_total, 'Lbase', Lbase)

# map gen_id -> (table, index)
def parse(gid):
    tab, idx = gid.rsplit('_',1)
    return tab, int(idx)

# branch list
branches = []
for _,row in limits.iterrows():
    tab, idx = row.branch_id.rsplit('_',1)
    branches.append((tab, int(idx), row.from_bus, row.to_bus, row.normal_mw, row.emergency_mw))
print(len(branches))

def set_dispatch(net, h, x):
    total = h*Lbase + x
    frac = total/cap_total
    # zero all loads then set background
    net.load.p_mw = h*base_load.values
    net.load.q_mvar = 0.0
    # dc load: add extra load at bus 6
    # (created once outside)
    net.load.loc[net._dc_load_idx, 'p_mw'] = x
    for _,g in gens.iterrows():
        tab, idx = parse(g.gen_id)
        net[tab].loc[idx, 'p_mw'] = g.p_max_mw*frac
    # sgen q zero
    net.sgen.q_mvar = 0.0
    net.gen.q_mvar = 0.0

def get_flows(net):
    pp.rundcpp(net)
    f = {}
    for tab, idx, fb, tb, nrm, emg in branches:
        if tab=='line':
            f[(tab,idx)] = net.res_line.loc[idx,'p_from_mw']
        else:
            f[(tab,idx)] = net.res_trafo.loc[idx,'p_hv_mw']
    return f

def connected(net, outage=None):
    G = nx.Graph()
    G.add_nodes_from(net.bus.index)
    for i,row in net.line.iterrows():
        if not row.in_service: continue
        if outage==('line',i): continue
        G.add_edge(row.from_bus, row.to_bus)
    for i,row in net.trafo.iterrows():
        if not row.in_service: continue
        if outage==('trafo',i): continue
        G.add_edge(row.hv_bus, row.lv_bus)
    return nx.is_connected(G)

net = copy.deepcopy(net0)
dc_idx = pp.create_load(net, bus=6, p_mw=0.0, q_mvar=0.0)
net._dc_load_idx = dc_idx

results = {}  # outage key -> {'A': dict flows, 'B': dict flows}
outages = [None] + [(b[0],b[1]) for b in branches]
for out in outages:
    key = 'base' if out is None else f'{out[0]}_{out[1]}'
    if not connected(net, out):
        print('skip islanding', key); continue
    # set outage
    for tab in ['line','trafo']:
        net[tab].in_service = True
    if out is not None:
        net[out[0]].loc[out[1],'in_service'] = False
    set_dispatch(net, 1.0, 0.0)
    fA = get_flows(net)
    set_dispatch(net, 0.0, 1.0)
    fB = get_flows(net)
    results[key] = {'A': {f'{k[0]}_{k[1]}':v for k,v in fA.items()},
                    'B': {f'{k[0]}_{k[1]}':v for k,v in fB.items()}}
    # restore
    if out is not None:
        net[out[0]].loc[out[1],'in_service'] = True

json.dump(results, open('coef.json','w'))
print('scenarios:', len(results))

# verify linearity at random h,x with actual rundcpp
rng = np.random.default_rng(0)
net.line.in_service=True; net.trafo.in_service=True
for trial in range(3):
    h = rng.uniform(0.5,1.2); x = rng.uniform(100,200)
    set_dispatch(net,h,x)
    f = get_flows(net)
    err = max(abs(v - (h*results['base']['A'][f'{k[0]}_{k[1]}']+x*results['base']['B'][f'{k[0]}_{k[1]}'])) for k,v in f.items())
    print('lin check err', err)