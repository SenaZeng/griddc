import pandapower as pp, numpy as np, pandas as pd, json, copy
import networkx as nx

# load solution
sol=json.load(open('lp_dispatch.json'))
dc=sol['value']
dispatch=sol['dispatch']
print('dc', dc)

net=pp.from_json('network.json')
gens=pd.read_csv('generators.csv')
limits=pd.read_csv('limits.csv')
normal=limits['normal_mw'].values.astype(float)
emergency=limits['emergency_mw'].values.astype(float)
n_line=len(net.line); n_trafo=len(net.trafo); n_branch=n_line+n_trafo

# Set loads: original + DC at bus 1
# Save original p
net.load['p_mw']=net.load['p_mw'].copy()  # h=1
# Add DC load at bus 1
pp.create_load(net, 1, p_mw=dc, q_mvar=0.0, name='dc', in_service=True)

# Set generation dispatch
# map name to bus/max and type
gen_rows={r['gen_id']: r for _,r in gens.iterrows()}
for _,r in gens.iterrows():
    name=r['gen_id']; val=dispatch[name]
    if name.startswith('gen_'):
        idx=int(name.split('_')[1])
        # gen_0..9 correspond net.gen index order? likely yes. But ensure mapping by id and bus
        # find in net.gen matching index? We'll set by index from name
        net.gen.loc[idx,'p_mw']=val
    elif name.startswith('sgen_'):
        idx=int(name.split('_')[1])
        net.sgen.loc[idx,'p_mw']=val
    elif name=='ext_grid_0':
        net.ext_grid.loc[0,'p_mw']=val
print('total gen set', net.gen.p_mw.sum()+net.sgen.p_mw.sum()+net.ext_grid.p_mw.sum())
print('total load', net.load.p_mw.sum())

# base run
pp.rundcpp(net, check_connectivity=False)
flow_base=np.r_[net.res_line.p_from_mw.values, net.res_trafo.p_hv_mw.values]
print('base max violation', np.max(np.abs(flow_base)-normal))
for j in range(n_branch):
    if abs(flow_base[j]) > normal[j]+1e-7:
        print('base viol', j, flow_base[j], normal[j])

# N-1 runs
max_viol=0
viol=[]
for k in range(n_branch):
    net2=copy.deepcopy(net)
    if k<n_line:
        f=int(net2.line.loc[k,'from_bus']); t=int(net2.line.loc[k,'to_bus'])
        net2.line.loc[k,'in_service']=False
    else:
        f=int(net2.trafo.loc[k-n_line,'hv_bus']); t=int(net2.trafo.loc[k-n_line,'lv_bus'])
        net2.trafo.loc[k-n_line,'in_service']=False
    # check connectivity
    G=nx.Graph()
    for _,r in net2.line.iterrows():
        if r.in_service: G.add_edge(int(r.from_bus), int(r.to_bus))
    for _,r in net2.trafo.iterrows():
        if r.in_service: G.add_edge(int(r.hv_bus), int(r.lv_bus))
    if not nx.is_connected(G):
        print('skip disconnected outage', k)
        continue
    try:
        pp.rundcpp(net2, check_connectivity=False)
    except Exception as e:
        print('run error outage', k, e)
        continue
    flow=np.r_[net2.res_line.p_from_mw.values, net2.res_trafo.p_hv_mw.values]
    # flow for outaged branch may be zero or nan? check
    for j in range(n_branch):
        if j==k: continue
        v=abs(flow[j])-emergency[j]
        if v>max_viol: max_viol=v
        if v>1e-7:
            viol.append((k,j,flow[j],emergency[j],v))
print('max violation over all', max_viol)
print('violations', viol[:20], 'count', len(viol))