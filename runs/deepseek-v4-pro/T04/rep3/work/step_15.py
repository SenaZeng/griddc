import numpy as np, pandas as pd, pandapower as pp, copy, networkx as nx, json

# load solution
sol=np.load('solution_raw.npz', allow_pickle=True)
P=sol['P']; Pdc=float(sol['Pdc']); gen_ids=list(sol['gen_ids'])
print('Pdc', Pdc)
dispatch={gid: float(P[i]) for i,gid in enumerate(gen_ids)}
print(json.dumps(dispatch, indent=2))

gen_df=pd.read_csv('generators.csv')
limits=pd.read_csv('limits.csv')
limit_map={r.branch_id:(r.normal_mw,r.emergency_mw) for _,r in limits.iterrows()}

net0=pp.from_json('network.json')
# add dc load? We'll create fresh for each scenario.
def apply_dispatch(net):
    # set gen/sgen p according to dispatch
    for i,row in gen_df.iterrows():
        gid=row.gen_id; val=dispatch[gid]
        if gid.startswith('gen_'):
            idx=int(gid.split('_')[1]); net.gen.at[idx,'p_mw']=val
        elif gid.startswith('sgen_'):
            idx=int(gid.split('_')[1]); net.sgen.at[idx,'p_mw']=val
        elif gid.startswith('ext_grid'):
            pass
    if Pdc>0:
        pp.create_load(net, 1, p_mw=Pdc, name='dc')
    return net

def connected(net):
    G=nx.Graph(); G.add_nodes_from(net.bus.index)
    for _,l in net.line.iterrows():
        if l.in_service: G.add_edge(int(l.from_bus),int(l.to_bus))
    for _,t in net.trafo.iterrows():
        if t.in_service: G.add_edge(int(t.hv_bus),int(t.lv_bus))
    return nx.is_connected(G)

def check_flows(net, normal=True):
    pp.rundcpp(net, trafo_model='pi', check_connectivity=False, init='flat')
    ext=net.res_ext_grid.p_mw.iloc[0]
    viol=[]
    for idx in net.line.index:
        fid=f'line_{idx}'
        if not net.line.at[idx,'in_service']:
            continue
        f=net.res_line.at[idx,'p_from_mw']
        lim=limit_map[fid][0 if normal else 1]
        if abs(f)>lim+1e-6:
            viol.append((fid,float(f),float(lim)))
    for idx in net.trafo.index:
        fid=f'trafo_{idx}'
        if not net.trafo.at[idx,'in_service']:
            continue
        f=net.res_trafo.at[idx,'p_hv_mw']
        lim=limit_map[fid][0 if normal else 1]
        if abs(f)>lim+1e-6:
            viol.append((fid,float(f),float(lim)))
    return ext, viol

# normal
net=apply_dispatch(copy.deepcopy(net0))
ext,viol=check_flows(net, normal=True)
print('normal ext', ext, 'viol', viol)
# contingency all branches
conting_viol=[]
for _,r in limits.iterrows():
    bid=r.branch_id; typ,idx=bid.split('_'); idx=int(idx)
    net=copy.deepcopy(net0)
    if typ=='line': net.line.at[idx,'in_service']=False
    else: net.trafo.at[idx,'in_service']=False
    if not connected(net):
        continue
    apply_dispatch(net)
    ext,viol=check_flows(net, normal=False)
    if viol:
        conting_viol.append((bid, ext, viol))
print('num contingency violations', len(conting_viol))
for item in conting_viol[:20]: print(item)
