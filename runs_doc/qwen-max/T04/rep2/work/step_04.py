import pandapower as pp, numpy as np, pandas as pd, networkx as nx, json, copy

net0 = pp.from_json('network.json')
gens = pd.read_csv('generators.csv')
limits = pd.read_csv('limits.csv')
prof = pd.read_csv('load_profile.csv')
h = float(prof.loc[prof.hour==1,'h'].iloc[0])
L = float(net0.load.p_mw.sum()*h)
print('total load', L, 'total cap', gens.p_max_mw.sum())

branches = []
for _,r in limits.iterrows():
    et, idx = r.branch_id.split('_'); idx=int(idx)
    branches.append((et, idx, r.normal_mw, r.emergency_mw))

def set_dispatch(net, pvals):
    # pvals dict gen_id->mw ; ext_grid ignored (slack)
    for _,r in gens.iterrows():
        gid=r.gen_id; p=pvals.get(gid,0.0)
        if gid.startswith('gen_'):
            net.gen.at[int(gid[4:]),'p_mw']=p
        elif gid.startswith('sgen_'):
            net.sgen.at[int(gid[5:]),'p_mw']=p
    net.load.scaling = h

def flows(net):
    pp.rundcpp(net)
    f=[]
    for et,idx,_,_ in branches:
        if et=='line': f.append(net.res_line.at[idx,'p_from_mw'])
        else: f.append(net.res_trafo.at[idx,'p_hv_mw'])
    return np.array(f)

def connected(net):
    g=nx.Graph(); g.add_nodes_from(net.bus.index)
    for _,r in net.line[net.line.in_service].iterrows(): g.add_edge(r.from_bus,r.to_bus)
    for _,r in net.trafo[net.trafo.in_service].iterrows(): g.add_edge(r.hv_bus,r.lv_bus)
    return nx.is_connected(g)

unit_ids = [g for g in gens.gen_id if g!='ext_grid_0']

def build_case(out=None):
    net = pp.from_json('network.json')
    if out is not None:
        et,idx = out
        net[et].at[idx,'in_service']=False
    if not connected(net): return None
    # reference: all units 0, no DC load
    set_dispatch(net, {})
    fref = flows(net)
    A = np.zeros((len(branches), len(unit_ids)))
    for j,gid in enumerate(unit_ids):
        set_dispatch(net, {gid:1.0})
        A[:,j] = flows(net)-fref
    # DC load sensitivity: add 1 MW at bus 1
    set_dispatch(net, {})
    li = pp.create_load(net, bus=1, p_mw=1.0, scaling=1.0)
    aD = flows(net)-fref
    return fref, A, aD

cases = {}
base = build_case()
cases['base']=base
skipped=[]
for et,idx,nm,em in branches:
    c = build_case((et,idx))
    if c is None: skipped.append(f'{et}_{idx}')
    else: cases[f'{et}_{idx}']=c
print('skipped (islanding):', skipped)
np.savez('model.npz', **{k+'_'+s: v for k,(fr,A,aD) in cases.items() for s,v in [('f',fr),('A',A),('D',aD)]})
json.dump({'unit_ids':unit_ids,'L':L,'skipped':skipped,
           'branches':[list(b) for b in branches]}, open('model_meta.json','w'))
print('base flows sample', base[0][:5], 'cases', len(cases))