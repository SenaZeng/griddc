import pandapower as pp, pandas as pd, numpy as np, json, networkx as nx

gens = pd.read_csv('generators.csv')
lims = pd.read_csv('limits.csv')
task = json.load(open('task.json'))
h = float(pd.read_csv('load_profile.csv').h.iloc[0])

base = pp.from_json('network.json')
base_load_p = base.load.p_mw.copy()*h
total_cap = gens.p_max_mw.sum()
D = base_load_p.sum()
print('total_cap', total_cap, 'D', D)

# map generators
def set_dispatch(net, Pdc):
    total = D + Pdc
    for _,g in gens.iterrows():
        gid = g.gen_id; p = g.p_max_mw/total_cap*total
        kind, idx = gid.split('_')
        idx = int(idx)
        if kind=='gen': net.gen.at[idx,'p_mw']=p
        elif kind=='sgen': net.sgen.at[idx,'p_mw']=p
        elif kind=='ext': net.ext_grid.at[idx,'p_mw']=p
    net.load.p_mw = base_load_p.values
    net.load.q_mvar = 0.0
    # data center load
    dc = net.load.index[net.load.get('name','')=='DC'] if 'name' in net.load else []
    # simpler: manage externally
    return

def make_net(Pdc):
    net = pp.from_json('network.json')
    set_dispatch(net, Pdc)
    pp.create_load(net, bus=task['bus'], p_mw=Pdc, q_mvar=0.0, name='DC')
    return net

branches = list(lims.branch_id)
def get_flows(net):
    f = {}
    for b in branches:
        kind, idx = b.split('_'); idx=int(idx)
        if kind=='line':
            f[b] = net.res_line.at[idx,'p_from_mw']
        else:
            f[b] = net.res_trafo.at[idx,'p_hv_mw']
    return f

def connected(net):
    G = nx.Graph()
    G.add_nodes_from(net.bus.index[net.bus.in_service])
    for _,r in net.line[net.line.in_service].iterrows():
        G.add_edge(r.from_bus, r.to_bus)
    for _,r in net.trafo[net.trafo.in_service].iterrows():
        G.add_edge(r.hv_bus, r.lv_bus)
    return nx.is_connected(G)

# limits with override
lim = {}
for _,r in lims.iterrows():
    n,e = r.normal_mw, r.emergency_mw
    if r.branch_id == task['branch']:
        n,e = task['new_limits']
    lim[r.branch_id] = (n,e)

lo, hi = 0.0, np.inf
binding = []

def apply_constraints(a, bcoef, L, tag):
    global lo, hi, binding
    # |a + b*P| <= L, P in [lo,hi]
    if abs(bcoef) < 1e-12:
        if abs(a) > L + 1e-9:
            print('INFEASIBLE constant', tag, a, L)
            hi = -1
        return
    r1 = (L - a)/bcoef; r2 = (-L - a)/bcoef
    l_, h_ = min(r1,r2), max(r1,r2)
    if l_ > lo: lo = l_
    if h_ < hi:
        hi = h_; binding = [(tag, a, bcoef, L)]
    elif abs(h_-hi)<1e-9:
        binding.append((tag,a,bcoef,L))

scenarios = [('base', None)] + [(b, b) for b in branches]
for name, out in scenarios:
    flows = {}
    ok = True
    for P in (0.0, 100.0):
        net = make_net(P)
        if out is not None:
            kind, idx = out.split('_'); idx=int(idx)
            tbl = net.line if kind=='line' else net.trafo
            tbl.at[idx,'in_service']=False
        if not connected(net):
            ok=False; print('skip disconnected:', out); break
        pp.rundcpp(net)
        flows[P] = get_flows(net)
        if name=='base' and P==0.0:
            print('ext_grid p at P=0:', net.res_ext_grid.p_mw.values, 'expected', 197/total_cap*D)
    if not ok: continue
    Lidx = 0 if name=='base' else 1
    for b in branches:
        if b == out: continue
        a = flows[0.0][b]; bc = (flows[100.0][b]-flows[0.0][b])/100.0
        apply_constraints(a, bc, lim[b][Lidx], (name,b))

print('feasible P range:', lo, hi)
print('binding:', binding)
json.dump({'lo':lo,'hi':hi}, open('range.json','w'))