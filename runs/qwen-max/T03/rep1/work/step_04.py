import pandapower as pp, pandas as pd, numpy as np, networkx as nx, json, copy

net0 = pp.from_json('network.json')
gens = pd.read_csv('generators.csv')
lim = pd.read_csv('limits.csv')
h = float(pd.read_csv('load_profile.csv').h.iloc[0])
L = float((net0.load.p_mw*net0.load.scaling).sum())*h
Ptot = float(gens.p_max_mw.sum())
print('L=',L,'Ptot=',Ptot,'cap bound=',Ptot-L)

# verify limits mapping
for _,r in lim.iterrows():
    typ,idx = r.branch_id.split('_'); idx=int(idx)
    if typ=='line':
        assert net0.line.at[idx,'from_bus']==r.from_bus and net0.line.at[idx,'to_bus']==r.to_bus
    else:
        assert net0.trafo.at[idx,'hv_bus']==r.from_bus and net0.trafo.at[idx,'lv_bus']==r.to_bus
print('mapping ok')

branch_ids = list(lim.branch_id)
normal = dict(zip(lim.branch_id, lim.normal_mw))
emerg  = dict(zip(lim.branch_id, lim.emergency_mw))

def make_net(Pdc):
    net = copy.deepcopy(net0)
    net.gen = net.gen.iloc[0:0]
    net.sgen = net.sgen.iloc[0:0]
    net.load.p_mw = net0.load.p_mw*h
    total = L + Pdc
    for _,g in gens.iterrows():
        if g.gen_id.startswith('ext_grid'): continue
        share = g.p_max_mw*total/Ptot
        pp.create_sgen(net, bus=int(g.bus), p_mw=share, q_mvar=0.0)
    pp.create_load(net, bus=1, p_mw=Pdc, q_mvar=0.0)
    return net

def flows(net):
    pp.rundcpp(net)
    f = {}
    for i in net.line.index:
        f[f'line_{i}'] = net.res_line.at[i,'p_from_mw']
    for i in net.trafo.index:
        f[f'trafo_{i}'] = net.res_trafo.at[i,'p_hv_mw']
    return f, net.res_ext_grid.p_mw.iloc[0]

# base affine
f0,eg0 = flows(make_net(0.0))
f1,eg1 = flows(make_net(1000.0))
print('ext_grid at P=0:',eg0,' expected share:',197.0*L/Ptot)
print('ext_grid at P=1000:',eg1,' expected:',197.0*(L+1000)/Ptot)
# linearity check
fm,egm = flows(make_net(300.0))
err = max(abs(fm[b]-(f0[b]+(f1[b]-f0[b])*0.3)) for b in branch_ids)
print('linearity err:',err)

# connectivity graph
G = nx.Graph()
G.add_nodes_from(net0.bus.index)
for _,r in lim.iterrows():
    G.add_edge(r.from_bus, r.to_bus, key=r.branch_id)

def connected_without(bid):
    r = lim[lim.branch_id==bid].iloc[0]
    H = nx.MultiGraph()
    H.add_nodes_from(net0.bus.index)
    for _,rr in lim.iterrows():
        if rr.branch_id==bid: continue
        H.add_edge(rr.from_bus, rr.to_bus)
    return nx.is_connected(H)

constraints = []  # (label, a, b, M)
for b in branch_ids:
    constraints.append((f'base_{b}', f0[b], (f1[b]-f0[b])/1000.0, normal[b]))

skipped=[]
for bid in branch_ids:
    if not connected_without(bid):
        skipped.append(bid); continue
    typ,idx = bid.split('_'); idx=int(idx)
    n_a = make_net(0.0); n_b = make_net(1000.0)
    if typ=='line':
        n_a.line.at[idx,'in_service']=False; n_b.line.at[idx,'in_service']=False
    else:
        n_a.trafo.at[idx,'in_service']=False; n_b.trafo.at[idx,'in_service']=False
    fa,_ = flows(n_a); fb,_ = flows(n_b)
    for b in branch_ids:
        if b==bid: continue
        constraints.append((f'{bid}_out_{b}', fa[b], (fb[b]-fa[b])/1000.0, emerg[b]))

print('skipped outages (islanding):',skipped)

lo, hi = 0.0, Ptot-L
binding=[]
for label,a,b,M in constraints:
    if abs(b)<1e-12:
        if abs(a)>M+1e-9: print('INFEASIBLE const',label,a,M)
        continue
    u1=(M-a)/b; u2=(-M-a)/b
    ub=max(u1,u2); lb=min(u1,u2)
    if ub<hi:
        hi=ub; binding=[(label,a,b,M)]
    elif abs(ub-hi)<1e-9:
        binding.append((label,a,b,M))
    lo=max(lo,lb)
print('lo=',lo,'hi=',hi)
print('binding:',binding)
json.dump({'hi':hi,'lo':lo,'binding':binding}, open('bounds.json','w'), indent=1)