import pandapower as pp, pandas as pd, numpy as np, networkx as nx, json, time

net = pp.from_json('network.json')
gens = pd.read_csv('generators.csv'); limits = pd.read_csv('limits.csv')
lp = pd.read_csv('load_profile.csv'); hvals=lp['h'].values
sch = np.load('schedule.npz'); x = sch['x']
Ltot = net.load.p_mw.sum(); SumPmax = gens.p_max_mw.sum(); P=157.3
dc_idx = pp.create_load(net, bus=7, p_mw=0.0, q_mvar=0.0)
branches=[]
for _, r in limits.iterrows():
    typ, idx = r.branch_id.split('_'); branches.append((typ,int(idx),r.normal_mw,r.emergency_mw))

def connected(net):
    G=nx.Graph(); G.add_nodes_from(net.bus.index)
    for _,l in net.line[net.line.in_service].iterrows(): G.add_edge(l.from_bus,l.to_bus)
    for _,t in net.trafo[net.trafo.in_service].iterrows(): G.add_edge(t.hv_bus,t.lv_bus)
    return nx.is_connected(G)

t0=time.time()
worst = -1e9; worst_info=None
scen = [('base',None,None)] + [(t,i,nm) for t,i,_,_ in branches for nm in [None]]
scen = [('base',None,None)] + [('N-1',t,i) for t,i,_,_ in branches]
for name,typ,idx in scen:
    if typ is not None:
        tab = net.line if typ=='line' else net.trafo
        tab.at[idx,'in_service']=False
    if not connected(net):
        tab.at[idx,'in_service']=True; continue
    mask = np.ones(len(branches),bool)
    lim = np.array([b[2] for b in branches]) if name=='base' else np.array([b[3] for b in branches])
    if typ is not None:
        j=[k for k,(t2,i2,_,_) in enumerate(branches) if t2==typ and i2==idx][0]; mask[j]=False
    for t in range(len(hvals)):
        h=hvals[t]; S=h*Ltot+x[t]
        net.load.scaling=h; net.load.at[dc_idx,'scaling']=1.0; net.load.at[dc_idx,'p_mw']=x[t]
        for _,g in gens.iterrows():
            gid=g.gen_id; p=g.p_max_mw*S/SumPmax
            if gid.startswith('gen_'): net.gen.at[int(gid.split('_')[1]),'p_mw']=p
            elif gid.startswith('sgen_'): net.sgen.at[int(gid.split('_')[1]),'p_mw']=p
        pp.rundcpp(net)
        f=np.concatenate([net.res_line.p_from_mw.values, net.res_trafo.p_hv_mw.values])
        viol = np.max((np.abs(f)-lim)[mask])
        if viol>worst: worst=viol; worst_info=(name,typ,idx,t+1)
    if typ is not None: tab.at[idx,'in_service']=True
print('worst violation (MW, should be <=0):', worst, worst_info)
print('time', time.time()-t0)
# also verify rule A balance and x>=0
print('x min', x.min())
phi = json.load(open('phi_result.json'))['phi']
print('phi', phi, 'max d', sch['d'].max(), 'phi*P', phi*P, 'max r', sch['r'].max(), 'rho*P', 0.15*P)