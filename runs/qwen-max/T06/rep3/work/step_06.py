import pandapower as pp, pandas as pd, numpy as np, json, networkx as nx

gens = pd.read_csv('generators.csv'); lims = pd.read_csv('limits.csv'); task = json.load(open('task.json'))
h = float(pd.read_csv('load_profile.csv').h.iloc[0])
base = pp.from_json('network.json'); base_load_p = base.load.p_mw.copy()*h
total_cap = gens.p_max_mw.sum(); D = base_load_p.sum()

def make_net(Pdc):
    net = pp.from_json('network.json'); total = D + Pdc
    for _,g in gens.iterrows():
        kind, idx = g.gen_id.rsplit('_',1); idx=int(idx)
        p = g.p_max_mw/total_cap*total
        if kind=='gen': net.gen.at[idx,'p_mw']=p
        elif kind=='sgen': net.sgen.at[idx,'p_mw']=p
        else: net.ext_grid.at[idx,'p_mw']=p
    net.load.p_mw = base_load_p.values; net.load.q_mvar = 0.0
    pp.create_load(net, bus=13, p_mw=Pdc, q_mvar=0.0, name='DC')
    return net

branches = list(lims.branch_id)
def get_flows(net):
    return {b: (net.res_line.at[int(b.split('_')[1]),'p_from_mw'] if b.startswith('line')
                else net.res_trafo.at[int(b.split('_')[1]),'p_hv_mw']) for b in branches}
def connected(net):
    G = nx.Graph(); G.add_nodes_from(net.bus.index[net.bus.in_service])
    for _,r in net.line[net.line.in_service].iterrows(): G.add_edge(r.from_bus,r.to_bus)
    for _,r in net.trafo[net.trafo.in_service].iterrows(): G.add_edge(r.hv_bus,r.lv_bus)
    return nx.is_connected(G)
lim = {r.branch_id: (task['new_limits'] if r.branch_id==task['branch'] else (r.normal_mw,r.emergency_mw)) for _,r in lims.iterrows()}

Pstar = json.load(open('range.json'))['hi']
print('Pstar =', Pstar)
for P in (Pstar, Pstar+0.01):
    worst = -1e9; worst_tag=None; worst_ratio=0
    for out in [None]+branches:
        net = make_net(P)
        if out is not None:
            kind, idx = out.split('_'); idx=int(idx)
            (net.line if kind=='line' else net.trafo).at[idx,'in_service']=False
        if not connected(net): continue
        pp.rundcpp(net)
        f = get_flows(net)
        for b in branches:
            if b==out: continue
            L = lim[b][0] if out is None else lim[b][1]
            m = abs(f[b]) - L
            if m > worst: worst=m; worst_tag=(out,b,f[b],L)
    print(f'P={P:.5f} worst violation={worst:.6f} at {worst_tag}')