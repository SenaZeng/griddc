import pandapower as pp, pandas as pd, numpy as np, networkx as nx, json, copy

net0 = pp.from_json('network.json')
gens = pd.read_csv('generators.csv')
limits = pd.read_csv('limits.csv')
P = 158.4; T = 168
cap_total = gens.p_max_mw.sum()
base_load = net0.load.p_mw.copy()
Lbase = base_load.sum()

def parse(gid):
    tab, idx = gid.rsplit('_',1); return tab, int(idx)

branches = []
for _,row in limits.iterrows():
    tab, idx = row.branch_id.rsplit('_',1)
    branches.append((tab, int(idx), row.normal_mw, row.emergency_mw))

net = copy.deepcopy(net0)
dc_idx = pp.create_load(net, bus=6, p_mw=0.0, q_mvar=0.0)

def set_dispatch(h, x):
    total = h*Lbase + x
    frac = total/cap_total
    net.load.loc[base_load.index, 'p_mw'] = h*base_load.values
    net.load.loc[base_load.index, 'q_mvar'] = 0.0
    net.load.loc[dc_idx, 'p_mw'] = x
    net.load.loc[dc_idx, 'q_mvar'] = 0.0
    for _,g in gens.iterrows():
        tab, idx = parse(g.gen_id)
        net[tab].loc[idx, 'p_mw'] = g.p_max_mw*frac
    net.sgen.q_mvar = 0.0
    net.gen.q_mvar = 0.0

def get_flows():
    pp.rundcpp(net)
    f = {}
    for tab, idx, nrm, emg in branches:
        if tab=='line':
            f[f'{tab}_{idx}'] = net.res_line.loc[idx,'p_from_mw']
        else:
            f[f'{tab}_{idx}'] = net.res_trafo.loc[idx,'p_hv_mw']
    return f

def connected(outage=None):
    G = nx.Graph(); G.add_nodes_from(net.bus.index)
    for i,row in net.line.iterrows():
        if not row.in_service or outage==('line',i): continue
        G.add_edge(row.from_bus, row.to_bus)
    for i,row in net.trafo.iterrows():
        if not row.in_service or outage==('trafo',i): continue
        G.add_edge(row.hv_bus, row.lv_bus)
    return nx.is_connected(G)

results = {}
outages = [None] + [(b[0],b[1]) for b in branches]
for out in outages:
    key = 'base' if out is None else f'{out[0]}_{out[1]}'
    if not connected(out):
        print('skip islanding', key); continue
    if out is not None:
        net[out[0]].loc[out[1],'in_service'] = False
    set_dispatch(1.0, 0.0); fA = get_flows()
    set_dispatch(0.0, 1.0); fB = get_flows()
    results[key] = {'A': fA, 'B': fB}
    if out is not None:
        net[out[0]].loc[out[1],'in_service'] = True

json.dump(results, open('coef.json','w'))
print('scenarios:', len(results))

rng = np.random.default_rng(0)
for trial in range(3):
    h = rng.uniform(0.5,1.2); x = rng.uniform(100,200)
    set_dispatch(h,x); f = get_flows()
    err = max(abs(v - (h*results['base']['A'][k]+x*results['base']['B'][k])) for k,v in f.items())
    print('lin check err', err)
# also check one contingency linearity
net.line.loc[19,'in_service']=False
h=0.9; x=170.0
set_dispatch(h,x); f=get_flows()
err = max(abs(v-(h*results['line_19']['A'][k]+x*results['line_19']['B'][k])) for k,v in f.items() if k!='line_19')
print('contingency lin err', err)