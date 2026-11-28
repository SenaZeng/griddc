import pandapower as pp, pandas as pd, numpy as np, networkx as nx, json

net = pp.from_json('network.json')
gens = pd.read_csv('generators.csv')
limits = pd.read_csv('limits.csv')
prof = pd.read_csv('load_profile.csv')
task = json.load(open('task.json'))
P = task['P']; T = task['hours']

base_load = net.load.p_mw.values.copy()
S = base_load.sum()
total_pmax = gens.p_max_mw.sum()

gen_map = []
for _,row in gens.iterrows():
    gid = row.gen_id
    tab, idx = gid.rsplit('_',1)
    idx = int(idx)
    gen_map.append((tab, idx, row.p_max_mw))
    assert net[tab].bus.at[idx]==row.bus, gid

branches = []
for _,row in limits.iterrows():
    bid = row.branch_id
    tab, idx = bid.rsplit('_',1); idx=int(idx)
    fb = net[tab].from_bus.at[idx] if tab=='line' else net[tab].hv_bus.at[idx]
    tb = net[tab].to_bus.at[idx] if tab=='line' else net[tab].lv_bus.at[idx]
    assert fb==row.from_bus and tb==row.to_bus, bid
    branches.append((tab,idx,row.normal_mw,row.emergency_mw))
NB = len(branches)

dc_idx = pp.create_load(net, bus=task['bus'], p_mw=0.0, name='dc')

def set_scenario(h, draw):
    net.load.loc[net.load.index!=dc_idx, 'p_mw'] = h*base_load
    net.load.at[dc_idx,'p_mw'] = draw
    L = h*S + draw
    for tab,idx,pm in gen_map:
        if tab=='ext_grid':
            continue
        net[tab].at[idx,'p_mw'] = pm*L/total_pmax
        net[tab].at[idx,'scaling'] = 1.0

def run_flows(h, draw):
    set_scenario(h,draw)
    pp.rundcpp(net, check_connectivity=False)
    f = np.zeros(NB)
    for k,(tab,idx,nm,em) in enumerate(branches):
        if tab=='line':
            f[k] = net.res_line.p_from_mw.at[idx] if net.line.in_service.at[idx] else 0.0
        else:
            f[k] = net.res_trafo.p_hv_mw.at[idx] if net.trafo.in_service.at[idx] else 0.0
    return f

def connected():
    g = nx.Graph()
    g.add_nodes_from(net.bus.index)
    for idx in net.line.index[net.line.in_service]:
        g.add_edge(net.line.from_bus.at[idx], net.line.to_bus.at[idx])
    for idx in net.trafo.index[net.trafo.in_service]:
        g.add_edge(net.trafo.hv_bus.at[idx], net.trafo.lv_bus.at[idx])
    return nx.is_connected(g)

assert connected()
fA = run_flows(0.0, 1.0); fB = run_flows(1.0, 0.0); fC = run_flows(0.0, 0.0)
alpha0 = fA - fC; beta0 = fB - fC; gamma0 = fC
print('gamma0 max abs:', np.abs(gamma0).max())
h,dr = 0.7, 100.0
print('lin check base:', np.abs(run_flows(h,dr)-(gamma0+alpha0*dr+beta0*h)).max())

topos = [('base', alpha0, beta0, gamma0, -1)]
skipped = []
for k,(tab,idx,nm,em) in enumerate(branches):
    net[tab].at[idx,'in_service'] = False
    if connected():
        a = run_flows(0.0,1.0); b = run_flows(1.0,0.0); c = run_flows(0.0,0.0)
        al,be,ga = a-c, b-c, c
        err = np.abs(run_flows(0.7,100.0)-(ga+al*100.0+be*0.7)).max()
        assert err < 1e-6, (k,err)
        topos.append((f'out_{k}', al, be, ga, k))
    else:
        skipped.append(k)
    net[tab].at[idx,'in_service'] = True
print('contingencies considered:', len(topos)-1, 'skipped:', skipped)

np.savez('model.npz',
         alpha=np.array([t[1] for t in topos]),
         beta=np.array([t[2] for t in topos]),
         gamma=np.array([t[3] for t in topos]),
         out=np.array([t[4] for t in topos]),
         normal=limits.normal_mw.values, emergency=limits.emergency_mw.values,
         h=prof.h.values, S=S, P=P)
print('saved')